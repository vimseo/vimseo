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
Deterministic validation case on the bending test analytical beam model against an analytical solution
======================================================================================================
"""

# %%
from __future__ import annotations

import logging

from vimseo import EXAMPLE_RUNS_DIR
from vimseo.analysis_nodes.validation_case.validation_case import (
    DeterministicValidationCase,
)
from vimseo.analysis_nodes.validation_case.validation_case import (
    DeterministicValidationCaseInputs,
)
from vimseo.analysis_nodes.validation_case.validation_case import (
    DeterministicValidationCaseSettings,
)
from vimseo.api import activate_logger
from vimseo.api import create_model
from vimseo.core.model_settings import IntegratedModelSettings
from vimseo.problems.beam_analytic.reference_dataset_builder import (
    bending_test_analytical_reference_dataset,
)

activate_logger(level=logging.INFO)

# %%
# First a model is created:
model_name = "BendingTestAnalytical"
load_case = "Cantilever"
model = create_model(
    model_name,
    load_case,
    model_options=IntegratedModelSettings(
        directory_archive_root=EXAMPLE_RUNS_DIR / "archive/validation_case",
        directory_scratch_root=EXAMPLE_RUNS_DIR / "scratch/validation_case",
        cache_file_path=EXAMPLE_RUNS_DIR
        / f"caches/validation_case/{model_name}_{load_case}.hdf",
    ),
)

# %%
# The samples are set from synthetic reference data already generated for this model,
# to which a bias is added to obtain non-zero error metrics.
reference_data = bending_test_analytical_reference_dataset(shift=10.0)["Cantilever"]
print("The measured data: ", reference_data)


# %%
# Then, the validation case analysis node is created and executed.
# The uncertainty of the measurements is given as a standard deviation:
validation_analysis_node = DeterministicValidationCase(
    working_directory="deterministic_validation_case"
)
results = validation_analysis_node.execute(
    inputs=DeterministicValidationCaseInputs(
        model=model,
        reference_data=reference_data,
    ),
    settings=DeterministicValidationCaseSettings(
        metric_names=[
            "RelativeErrorMetric",
            "AbsoluteErrorMetric",
        ],
        output_names=["reaction_forces"],
        typeb_uncertainties={"reaction_forces": 2.0},
    ),
)
validation_analysis_node.save_results()

# %%
# Post-processing the results.
#
# The validation result contains:
#
# - a dictionary mapping the error metric names and the output names to the
#   integrated metric values (by default, the mean over the validation points),
# - a dataset containing the element-wise error metrics, together with the simulated
#   data, the reference data and the input samples.
#
# Printing the result shows both:

print(validation_analysis_node.result)

# %%
# Validation results can be visualized as:
figs = validation_analysis_node.result.plot(
    metric_names=["RelativeErrorMetric"],
    output_names=["reaction_forces"],
)

# %%
# a parallel coordinates plot:
figs["parallel_coordinates_RelativeErrorMetric_reaction_forces"]

# %%
# an error scatter matrix:
figs["error_scatter_matrix_RelativeErrorMetric_reaction_forces"]

# %%
# a map of the error in the space of the inputs, with a cell per pair of input values:
figs["error_map_RelativeErrorMetric_reaction_forces"]

# %%
# a predict-versus-true plot, whose error bars show the uncertainty of the measurements:
figs["predict_vs_true_RelativeErrorMetric_reaction_forces"]

# %%
# a bar plot of the integrated metrics:
figs["integrated_metric_bars_RelativeErrorMetric"]
