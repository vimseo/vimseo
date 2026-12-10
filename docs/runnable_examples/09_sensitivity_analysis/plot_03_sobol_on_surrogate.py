# Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com
#
# This work is licensed under a BSD 0-Clause License.
#
# Permission to use, copy, modify, and/or distribute this software
# for any purpose with or without fee is hereby granted.
#
# THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL
# WARRANTIES WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED
# WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL
# THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT, INDIRECT,
# OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING
# FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT,
# NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION
# WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
"""
Sobol' analysis of the open-hole plate on a Gaussian process surrogate
=====================================================================

The Sobol' indices split the variance of an output
into the contributions of the inputs and of their interactions.
Their estimators need thousands of evaluations,
too many for a costly model.
A common workflow is then:

1. sample the model with a small DOE,
2. build a surrogate model from these samples,
   here a Gaussian process regressor,
3. estimate the Sobol' indices on the surrogate, which is cheap to evaluate.

The :class:`~.TanOpenHole` model, a plate with a hole under tension,
illustrates this workflow:
the Sobol' indices of its reserve factor rank the geometry, the load
and the ply strength by their contribution to its variability.

Executing the ``TanOpenHole`` model needs the ``mesh`` extra.
"""

# %%
# Import the packages
# -------------------
from __future__ import annotations

import logging

from gemseo.algos.parameter_space import ParameterSpace

from vimseo import EXAMPLE_RUNS_DIR
from vimseo.analysis_nodes.doe.doe import DOEAnalysisNode
from vimseo.analysis_nodes.doe.doe import DOEInputs
from vimseo.analysis_nodes.doe.doe import DOESettings
from vimseo.analysis_nodes.sensitivity.sensitivity import SensitivityAnalysisNode
from vimseo.analysis_nodes.sensitivity.sensitivity import SensitivityAnalysisNodeInputs
from vimseo.analysis_nodes.sensitivity.sensitivity import (
    SensitivityAnalysisNodeSettings,
)
from vimseo.analysis_nodes.sensitivity.sensitivity_settings import SobolAnalysisSettings
from vimseo.analysis_nodes.surrogate.surrogate import SurrogateAnalysisNode
from vimseo.analysis_nodes.surrogate.surrogate import SurrogateInputs
from vimseo.analysis_nodes.surrogate.surrogate import SurrogateSettings
from vimseo.api import activate_logger
from vimseo.api import create_model
from vimseo.core.base_discipline_model import BaseDisciplineModel
from vimseo.core.model_settings import IntegratedModelSettings

activate_logger(level=logging.INFO)

# %%
# The model and its uncertain inputs
# ----------------------------------
# The ``TanOpenHole`` model computes the stress field around the hole analytically,
# and the fibre-direction failure criterion at a distance ``d0`` from the hole edge
# (point-stress method). Its output ``reserve_factor`` is the inverse of the criterion.
model_name = "TanOpenHole"
load_case = "Tension"
model = create_model(
    model_name,
    load_case,
    model_options=IntegratedModelSettings(
        directory_archive_root=EXAMPLE_RUNS_DIR / "archive/sobol_surrogate",
        directory_scratch_root=EXAMPLE_RUNS_DIR / "scratch/sobol_surrogate",
        cache_file_path=EXAMPLE_RUNS_DIR
        / f"caches/sobol_surrogate/{model_name}_{load_case}_cache.hdf",
    ),
)
output_names = ["reserve_factor"]

# %%
# The hole radius, the plate width, the distance ``d0`` of the point-stress method,
# the far-field load and the tensile strength of the ply ``Xt`` are uncertain,
# with uniform distributions around their default values:
bounds = {
    "radius": (2.5, 4.0),
    "width": (28.0, 36.0),
    "d0": (0.5, 1.0),
    "load": (800.0, 1200.0),
    "Xt": (2000.0, 2600.0),
}


def create_parameter_space(margin: float = 0.0) -> ParameterSpace:
    """Create the parameter space, with bounds widened by a relative margin."""
    parameter_space = ParameterSpace()
    for name, (minimum, maximum) in bounds.items():
        delta = margin * (maximum - minimum)
        parameter_space.add_random_variable(
            name,
            "OTUniformDistribution",
            minimum=minimum - delta,
            maximum=maximum + delta,
        )
    return parameter_space


parameter_space = create_parameter_space()
parameter_space

# %%
# A small DOE of the model
# ------------------------
# The model is sampled by an optimized Latin Hypercube Sampling,
# which spreads few samples over the whole parameter space:
# its samples are not independent,
# which is fine to train a surrogate but not to estimate Sobol' indices.
#
# A surrogate is valid within the bounds of its training samples,
# which an LHS does not reach;
# the training domain is then widened by 5%
# so that the surrogate does not extrapolate over the parameter space.
doe_analysis_node = DOEAnalysisNode(working_directory="sobol_surrogate_doe_results")
doe_result = doe_analysis_node.execute(
    inputs=DOEInputs(model=model, parameter_space=create_parameter_space(0.05)),
    settings=DOESettings(output_names=output_names, algo="OT_OPT_LHS", n_samples=50),
)
doe_result.dataset

# %%
# The Gaussian process surrogate
# ------------------------------
# The :class:`~.SurrogateAnalysisNode` trains a Gaussian process regressor
# on the samples of the DOE,
# and assesses its quality by cross-validation.
surrogate_analysis_node = SurrogateAnalysisNode(
    working_directory="sobol_surrogate_gp_results"
)
surrogate_result = surrogate_analysis_node.execute(
    inputs=SurrogateInputs(model=model, dataset=doe_result.dataset),
    settings=SurrogateSettings(
        algo="GaussianProcessRegressor",
        output_names=output_names,
        quality_measures=["R2Measure"],
    ),
)

# %%
# The coefficient of determination R2 is close to 1 for a good surrogate;
# the cross-validation one (``kfolds``) tells how well it predicts new points:
surrogate_result.qualities

# %%
# The surrogate is a GEMSEO discipline.
# It is wrapped into a VIMSEO model, like any discipline,
# so that the analysis nodes can execute it.
# Its thousands of evaluations are not worth keeping in the archive:
# the directory of each one is deleted once it is complete.


class TanOpenHoleSurrogate(BaseDisciplineModel):
    """The Gaussian process surrogate of the ``TanOpenHole`` model."""

    _DISCIPLINE = surrogate_result.model
    _EXPECTED_LOAD_CASE = load_case


surrogate_model = TanOpenHoleSurrogate(
    load_case,
    **IntegratedModelSettings(
        directory_archive_root=EXAMPLE_RUNS_DIR / "archive/sobol_surrogate",
        directory_scratch_root=EXAMPLE_RUNS_DIR / "scratch/sobol_surrogate",
        directory_archive_persistency="DELETE_ALWAYS",
    ).model_dump(),
)

# %%
# The Sobol' analysis of the surrogate
# ------------------------------------
# The :class:`~.SensitivityAnalysisNode` samples the surrogate
# with the Sobol' analysis of GEMSEO, i.e. the DOE algorithm ``"OT_SOBOL_INDICES"``,
# whose pick-freeze design suits the estimators of the Sobol' indices.
# The settings of the Sobol' analysis are passed as a :class:`~.SobolAnalysisSettings`
# through ``sensitivity_settings``, e.g.:
#
# - ``compute_second_order``: whether to compute the second-order indices,
#   at the price of ``N(2+2d)`` evaluations instead of ``N(2+d)``,
#   where ``d`` is the number of inputs
#   and ``N`` the number of samples of the estimators,
# - ``algo``: the estimator of the indices, e.g. ``"Saltelli"`` or ``"Jansen"``,
# - ``confidence_level``: the level of the confidence intervals of the indices.
#
# The class of the settings selects the sensitivity analysis:
# :class:`~.MorrisAnalysisSettings` (default), :class:`~.HSICAnalysisSettings`
# or :class:`~.SobolAnalysisSettings`.
#
# The second-order indices, which quantify the interactions between pairs of inputs,
# need many samples to be estimated accurately; they are not computed here.
# Then, ``N = 500`` samples of the estimators
# need ``500 * (2 + 5) = 3500`` evaluations of the surrogate.
n_inputs = parameter_space.dimension
analysis_node = SensitivityAnalysisNode(working_directory="sobol_surrogate_results")
analysis_node.execute(
    inputs=SensitivityAnalysisNodeInputs(
        model=surrogate_model, parameter_space=parameter_space
    ),
    settings=SensitivityAnalysisNodeSettings(
        output_names=output_names,
        n_samples=500 * (2 + n_inputs),
        sensitivity_settings=SobolAnalysisSettings(
            compute_second_order=False, algo="Jansen"
        ),
    ),
)
analysis_node.save_results()

# %%
# The first-order index of an input is the share of the variance of the output
# due to this input alone;
# the total-order index adds its interactions with the other inputs.
# Their sum is close to 1 for an additive model,
# and the gap between the total-order index and the first-order one of an input
# reveals its interactions.
# An index close to zero can be slightly negative, because of the estimation error.
analysis_node.result.get_indices_dataframe("first")

# %%
analysis_node.result.get_indices_dataframe("total")

# %%
# The standard plot shows both with their confidence intervals,
# which narrow as ``N`` increases:
figures = analysis_node.result.plot(output_names=output_names)
figures["standard_plot_reserve_factor"]
