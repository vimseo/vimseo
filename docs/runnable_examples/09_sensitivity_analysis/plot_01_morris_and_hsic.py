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

# Copyright (c) 2019 IRT-AESE.
# All rights reserved.
#
# Contributors:
#    INITIAL AUTHORS -
#        :author: Jorge CAMACHO-CASERO
#    OTHER AUTHORS   - MACROSCOPIC CHANGES
"""
Global sensitivity analysis: Morris and HSIC
============================================

The :class:`~.SensitivityAnalysisNode` ranks the inputs of a model
by their influence on its outputs over a whole parameter space,
with the Morris or the HSIC method.
It either samples the model itself
or uses the samples of a DOE prepared in advance.
``BendingTestAnalytical`` is used to illustrate the use of this analysis node.

For a local analysis around nominal values, see the One-factor-at-a-Time example.
For the Sobol' method, see the example of the Sobol' analysis on a surrogate.

The last section, with runs archived in MLflow, needs the ``mlflow`` extra.
"""

# %%
# Import the packages
# --------------------------
# %%
from __future__ import annotations

import logging
import shutil

from vimseo import EXAMPLE_RUNS_DIR
from vimseo.analysis_nodes.doe.doe import DOEAnalysisNode
from vimseo.analysis_nodes.doe.doe import DOEInputs
from vimseo.analysis_nodes.doe.doe import DOESettings
from vimseo.analysis_nodes.sensitivity.sensitivity import SensitivityAnalysisNode
from vimseo.analysis_nodes.sensitivity.sensitivity import SensitivityAnalysisNodeInputs
from vimseo.analysis_nodes.sensitivity.sensitivity import (
    SensitivityAnalysisNodeSettings,
)
from vimseo.analysis_nodes.sensitivity.sensitivity_settings import (
    MorrisAnalysisSettings,
)
from vimseo.analysis_nodes.space.space_analysis_node import SpaceAnalysisNode
from vimseo.api import activate_logger
from vimseo.api import create_model
from vimseo.api import open_model_results
from vimseo.core.model_settings import IntegratedModelSettings

activate_logger(level=logging.INFO)

# %%
# Analysis definition
# --------------------------
# Let's start instantiate a model:
model_name = "BendingTestAnalytical"
load_case = "Cantilever"
model = create_model(
    model_name,
    load_case,
    model_options=IntegratedModelSettings(
        directory_archive_root=EXAMPLE_RUNS_DIR / "archive/sensitivity",
        directory_scratch_root=EXAMPLE_RUNS_DIR / "scratch/sensitivity",
        cache_file_path=EXAMPLE_RUNS_DIR
        / f"caches/sensitivity/{model_name}_{load_case}_cache.hdf",
    ),
)

# %%
# Create a parameter space
# --------------------------
# Based on the above, we create a parameter space. In this example, all the
# parameters are defined by Uniform distributions. The parameter spaces are built
# with the help of the SpaceAnalysisNode. By default, a parameter space
# per load case is generated (if load_cases=None):

space_analysis_node = SpaceAnalysisNode(working_directory="SpaceAnalysisNode_results")
print(space_analysis_node.get_available_space_builders())

# %%
# First, consider all input variables of the model except "relative_load_location".

retained_variables = model.get_input_data_names()
retained_variables.remove("relative_load_location")
space_analysis_node.execute(
    distribution_name="OTTriangularDistribution",
    space_builder_name="FromModelCenterAndCov",
    variable_names=retained_variables,
    use_default_values_as_center=True,
    model=model,
    cov=0.05,
)

# %%
# Then, specifically for "relative_load_location".

space_analysis_node.execute(
    distribution_name="OTTriangularDistribution",
    space_builder_name="FromCenterAndCov",
    center_values={"relative_load_location": 0.9},
    cov=0.05,
)
print(space_analysis_node.parameter_space)

# %%
# Using the SensitivityAnalysisNode
# -------------------------
# The analysis node samples the model over the parameter space
# and computes the sensitivity indices through the GEMSEO API.
# The settings of the analysis are:
#
# - ``sensitivity_algo``: the sensitivity method,
#   either ``"MorrisAnalysis"`` (default), ``"HSICAnalysis"`` or ``"SobolAnalysis"``,
# - ``n_samples``: the number of samples; if 0, it is deduced from the method,
#   e.g. ``n_replicates`` times the number of inputs plus one for Morris,
# - ``sensitivity_settings``: the settings of the sensitivity method,
#   whose class depends on it: :class:`~.MorrisAnalysisSettings`,
#   :class:`~.HSICAnalysisSettings` or :class:`~.SobolAnalysisSettings`.
#   If ``None``, the default settings of the method are used.
#
# The settings of the Morris method include ``n_replicates``,
# the number of One-factor-at-a-Time trajectories,
# each one starting from a random point;
# along a trajectory, each input varies in turn,
# the previous ones keeping their new values.
output_names = ["reaction_forces", "deflection_at_load_point", "maximum_deflection"]
analysis_node = SensitivityAnalysisNode(
    working_directory="sensitivity_analysis_node_results"
)
analysis_node.execute(
    inputs=SensitivityAnalysisNodeInputs(
        model=model, parameter_space=space_analysis_node.parameter_space
    ),
    settings=SensitivityAnalysisNodeSettings(
        output_names=output_names,
        sensitivity_algo="MorrisAnalysis",
        sensitivity_settings=MorrisAnalysisSettings(n_replicates=5),
    ),
)
analysis_node.save_results()
print(analysis_node.result)

# %%
# The Morris indices are, for each output and input component,
# statistics of the elementary effects of the input over the trajectories:
#
# - ``mu``: their mean,
# - ``mu_star``: the mean of their absolute values,
#   which measures the influence of the input,
# - ``sigma``: their standard deviation,
#   which reveals non-linear effects and interactions,
# - ``relative_sigma``: ``sigma`` divided by ``mu_star``,
# - ``min`` and ``max``: the extrema of their absolute values.
#
# They can be tabulated; by default, the main indices ``mu_star`` are used:
analysis_node.result.get_indices_dataframe()

# %%
# Standard plots of a Morris analysis can be shown:
# a radar plot of the indices, a bar plot and a ($\mu^*$, $\sigma$) plot
# for each output.
# Here, the interactive bar plot:
figures = analysis_node.result.plot(output_names=output_names)
figures["bar_plot"]

# %%
# Using the samples of a DOE prepared in advance
# ----------------------------------------------
# The samples can be computed beforehand by a :class:`~.DOEAnalysisNode`,
# for instance on a cluster,
# and then its result is passed to the :class:`~.SensitivityAnalysisNode` as ``doe_result``:
# the model is not executed again.
# This result records the DOE algorithm, which the analysis node checks.
#
# For a Morris analysis, the DOE must be generated by the DOE algorithm
# ``"MorrisDOE"``,
# whose ``n_samples`` is the number of replicates times the number of inputs plus one.
# Its settings are passed through ``algo_settings``,
# here the relative step of the trajectories in the unit hypercube.
n_replicates = 5
doe_analysis_node = DOEAnalysisNode(working_directory="morris_doe_results")
doe_analysis_node.execute(
    inputs=DOEInputs(model=model, parameter_space=space_analysis_node.parameter_space),
    settings=DOESettings(
        output_names=output_names,
        algo="MorrisDOE",
        n_samples=n_replicates * (space_analysis_node.parameter_space.dimension + 1),
        algo_settings={"step": 0.05},
    ),
)
doe_analysis_node.result.dataset

# %%
# The Morris indices divide the output variations by the step of the DOE.
# This step is read from the settings recorded in the DOE result,
# so it does not have to be passed again and cannot differ from the samples.
analysis_node = SensitivityAnalysisNode(working_directory="morris_from_doe_results")
analysis_node.execute(
    inputs=SensitivityAnalysisNodeInputs(doe_result=doe_analysis_node.result),
    settings=SensitivityAnalysisNodeSettings(
        output_names=output_names, sensitivity_algo="MorrisAnalysis"
    ),
)
analysis_node.result.get_indices_dataframe("sigma")

# %%
# A HSIC analysis requires samples that are independent and distributed
# according to the probability distribution of the parameter space,
# i.e. a Monte Carlo sampling (``"OT_MONTE_CARLO"``, ``"OT_RANDOM"`` or ``"MC"``)
# or a Latin Hypercube Sampling that is not optimized
# (``"OT_LHS"``, ``"PYDOE_LHS"`` without ``criterion``
# or ``"LHS"`` without ``optimization``).
# An optimized Latin Hypercube Sampling or a quasi Monte Carlo sequence
# is not suitable: it spreads its samples, which are then not independent
# and bias the HSIC estimators.
doe_analysis_node = DOEAnalysisNode(working_directory="monte_carlo_doe_results")
doe_analysis_node.execute(
    inputs=DOEInputs(model=model, parameter_space=space_analysis_node.parameter_space),
    settings=DOESettings(
        output_names=output_names, algo="OT_MONTE_CARLO", n_samples=30
    ),
)

# %%
# The main HSIC indices are the ``r2_hsic`` ones,
# i.e. the HSIC indices normalized between 0 and 1.
analysis_node = SensitivityAnalysisNode(working_directory="hsic_from_doe_results")
analysis_node.execute(
    inputs=SensitivityAnalysisNodeInputs(doe_result=doe_analysis_node.result),
    settings=SensitivityAnalysisNodeSettings(
        output_names=output_names, sensitivity_algo="HSICAnalysis"
    ),
)
analysis_node.result.get_indices_dataframe()

# %%
# The HSIC indices rank the inputs.
# The analysis also tests, for each input and output,
# the hypothesis that the output is independent of the input.
# A p-value below a significance level, e.g. 5%, rejects this hypothesis:
# the input is influential.
# Above it, the hypothesis cannot be rejected
# and the input can be discarded, e.g. to reduce the dimension of the problem,
# even when the indices do not rank the inputs clearly.
# The p-values estimated by permutations do not rely on an asymptotic
# approximation, contrary to the ``"p_value_asymptotic"`` ones,
# which require many samples:
analysis_node.result.get_indices_dataframe("p_value_permutation")

# %%
# Using runs searched in an MLflow archive
# ----------------------------------------
# The samples of a HSIC analysis do not have to come from a DOE:
# any dataset of runs can be passed as ``dataset``,
# e.g. runs gathered over several studies and searched in an archive,
# as long as its input samples are independent
# and distributed according to the probability distribution of the inputs.
# Here, the runs are archived in [MLflow](https://mlflow.org),
# in the study ``"hsic_samples"``, i.e. the MLflow experiment of this name
# (see the examples of the data management).
# The archive of a previous execution of this example is deleted,
# and the model cache is disabled so that every point of the DOE is run and archived:
archive = {
    "archive_manager": "MlflowArchive",
    "directory_archive_root": EXAMPLE_RUNS_DIR / "archive/sensitivity_mlflow",
    "study_name": "hsic_samples",
}
shutil.rmtree(archive["directory_archive_root"], ignore_errors=True)

model = create_model(model_name, load_case, **archive)
model.cache = None

# %%
# The archive is populated by a Monte Carlo sampling;
# in practice, the runs would come from previous studies.
DOEAnalysisNode(working_directory="mlflow_doe_results").execute(
    inputs=DOEInputs(model=model, parameter_space=space_analysis_node.parameter_space),
    settings=DOESettings(
        output_names=output_names, algo="OT_MONTE_CARLO", n_samples=30
    ),
)

# %%
# The successful simulations of the model are opened from the archive.
# ``query`` could also filter on the inputs,
# but it would then restrict their distribution,
# so the samples would no longer follow the one of the parameter space.
model_results = open_model_results(
    **archive, model_name=model_name, load_case=load_case, failed=False
)
model_results

# %%
# They are converted into a dataset restricted to the inputs of the parameter space
# and to the analyzed outputs:
dataset = model_results.to_dataset(
    variable_names=[*space_analysis_node.parameter_space.variable_names, *output_names]
)
dataset

# %%
# The dataset is passed to the HSIC analysis.
# Its samples must still be independent and distributed
# according to the probability distribution of the inputs,
# which the analysis node cannot check, hence a warning.
# The analysis node wraps the dataset into a DOE result
# whose DOE algorithm is ``"Unstructured"``;
# like a DOE executed by the analysis node or prepared in advance,
# this DOE result is saved in the subdirectory ``DOEAnalysisNode`` of the analysis node.
analysis_node = SensitivityAnalysisNode(working_directory="hsic_from_mlflow_results")
analysis_node.execute(
    inputs=SensitivityAnalysisNodeInputs(dataset=dataset),
    settings=SensitivityAnalysisNodeSettings(
        output_names=output_names, sensitivity_algo="HSICAnalysis"
    ),
)
analysis_node.save_results()
analysis_node.result.get_indices_dataframe()
