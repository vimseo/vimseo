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
Usage of the model-to-model solution verification analysis node on a Finite-Element (Abaqus) model
=========================================================================================

Check an Abaqus cantilever beam model versus an analytical model with the
'CodeVerificationAgainstModelFromParameterSpace' analysis node using as input a parameter
space."""

# %%
from __future__ import annotations

import logging

from gemseo.utils.directory_creator import DirectoryNamingMethod

from vimseo import EXAMPLE_RUNS_DIR
from vimseo.analysis_nodes.space.space_analysis_node import SpaceAnalysisNode
from vimseo.analysis_nodes.verification.verification_vs_model_from_parameter_space import (
    CodeVerificationAgainstModelFromParameterSpace,
)
from vimseo.api import activate_logger
from vimseo.api import create_model
from vimseo.core.model_settings import IntegratedModelSettings

# %%
# We first define the logger level:
activate_logger(level=logging.INFO)

# %%
# In this example, the two models are compared over an input parameter space.
# So we need to generate a space of parameters.
# It is obtained using the ``SpaceAnalysisNode`` and choosing the ``FromModelCenterAndCov``
# builder.
space_analysis_node = SpaceAnalysisNode(working_directory="SpaceAnalysisNode_results")
space_analysis_node.execute(
    distribution_name="OTTriangularDistribution",
    space_builder_name="FromMinAndMax",
    minimum_values={
        "length": 200.0,
        "height": 5.0,
        "imposed_displacement": 0.0,
        "relative_load_location": 0.1,
    },
    maximum_values={
        "length": 1000.0,
        "height": 50.0,
        "imposed_displacement": 20.0,
        "relative_load_location": 1.0,
    },
)
print(space_analysis_node.parameter_space)


# %%
# Then let's create the model to verify:
model_name = "BendingTestAnalytical"
load_case = "Cantilever"
model = create_model(
    model_name,
    load_case,
    model_options=IntegratedModelSettings(
        directory_archive_root=EXAMPLE_RUNS_DIR / "archive/verification_vs_model",
        directory_scratch_root=EXAMPLE_RUNS_DIR / "scratch/verification_vs_model",
    ),
)
model.cache = None

# %%
# And the reference model:
model_2 = create_model(
    "BendingTestAnalytical",
    load_case,
    model_options=IntegratedModelSettings(
        directory_archive_root=EXAMPLE_RUNS_DIR
        / "archive/verification_vs_model_2nd_model",
        directory_scratch_root=EXAMPLE_RUNS_DIR
        / "scratch/verification_vs_model_2nd_model",
    ),
)
model_2.cache = None

# %%
# All inputs to the verification are now available.
# We create the verification analysis node we are interested in.
verificator = CodeVerificationAgainstModelFromParameterSpace(
    directory_naming_method=DirectoryNamingMethod.NUMBERED,
    working_directory="CodeVerificationAgainstModelFromParameterSpace_results",
)

# %%
# The options can be modified.
# Alternatively, options can be passed as keyword arguments to
# ``CodeVerificationAgainstModelFromParameterSpace()`` constructor.
verificator.options["metric_names"] = [
    "SquaredErrorMetric",
    "RelativeErrorMetric",
    "AbsoluteErrorMetric",
]

# %%
# The verification is now executed on 50 samples using by default an optimised Latin
# hypercube algorithm.
# Note that the verification is here restrained to the output variable
# ``reaction_forces``, and that a description of the verification can be provided.
verificator.execute(
    model=model,
    reference_model=model_2,
    parameter_space=space_analysis_node.result.parameter_space,
    n_samples=5,
    output_names=["reaction_forces", "maximum_deflection", "location_max_deflection"],
)

# %%
# The result contains the error metrics:
verificator.result.integrated_metrics

# %%
# And saved on disk.
verificator.save_results()

# %%
# The saved results can be loaded in a dashboard to be explored.
# The dashboard is opened by typing ``dashboard_results`` in a terminal
# (page **Analysis Node Results**); it requires the ``dashboard`` extra.
# The figures and the tables can also be written in a directory by typing
# ``visualize_analysis_node_result --uri path/to/the/result.hdf5``.

# %%
# The results can also be plotted from the Python API.
# It shows the scatter matrix of the inputs:
figures = verificator.result.plot(
    metric_names=["RelativeErrorMetric"],
    output_names=["reaction_forces"],
)

# %%
# a map of the errors for each pair of inputs, whose cells show the mean error of their
# samples (the errors are null here, since the model is compared to itself):
figures["error_map_RelativeErrorMetric_reaction_forces"]

# %%
# and an histogram of the errors:
figures["error_metric_histogram_RelativeErrorMetric_reaction_forces"]

# %%
# The numerical values of the result are available as tables,
# like the integrated metrics:
verificator.result.to_dataframes()["integrated_metrics"]
