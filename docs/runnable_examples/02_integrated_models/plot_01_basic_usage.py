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
#        :author: benedicte REINE
"""
Usage of the BendingTestAnalytical
==================================

BendingTestAnalytical is a simple model implemented for testing and training purpose.
"""

# %%
from __future__ import annotations

import logging

from gemseo.core.discipline import Discipline
from numpy import array

from vimseo import EXAMPLE_RUNS_DIR
from vimseo.api import activate_logger
from vimseo.api import create_model
from vimseo.core.model_settings import IntegratedModelSettings

activate_logger(level=logging.INFO)

# %%
# Introduction
#
# BendingTestAnalytical is based on Bernoulli beam theory. It is configured on imposed
# displacement. It computes the reaction forces and the displacement and moment along
# the beam.
#
# First, let's instantiate the model from the API:

model_name = "BendingTestAnalytical"
load_case = "Cantilever"
model_settings = IntegratedModelSettings(
    directory_archive_root=EXAMPLE_RUNS_DIR / "archive/basic_usage",
    directory_scratch_root=EXAMPLE_RUNS_DIR / "scratch/basic_usage",
    cache_file_path=EXAMPLE_RUNS_DIR
    / f"caches/basic_usage/{model_name}_{load_case}_cache.hdf",
)

model = create_model(
    model_name,
    load_case,
    model_options=model_settings,
)
model.set_cache(Discipline.CacheType.NONE)

# %%
# The model description can be accessed like this:
# Note that the load case contains the names of the boundary conditions,
# and the output variables to be plotted on x-y plots:
print(model.description)

# %%
# An illustration of the model can be shown:
model.show_image()
# and the path to the image accessed like this:
model.image_path

# %%
# Specific image can also be associated with the load case:
model.load_case.show_image()

# %%
# Executing the model with default parameters is straightforward:

model.execute()

# %%
# And input parameters could also be redefined.
# First get the list of parameters:

model.get_input_data_names()

# %%
# Then modify inputs, for instance, Young's modulus:

model.execute({"young_modulus": array([195000.0])})

# %%
# Switching load cases:
# A new model must be created to switch to another load case:
load_case = "ThreePoints"
model_settings = IntegratedModelSettings(
    directory_archive_root=EXAMPLE_RUNS_DIR / "archive/basic_usage",
    directory_scratch_root=EXAMPLE_RUNS_DIR / "scratch/basic_usage",
    cache_file_path=EXAMPLE_RUNS_DIR
    / f"caches/basic_usage/{model_name}_{load_case}_cache.hdf",
)
model = create_model(
    model_name,
    load_case,
    model_options=model_settings,
)

# It is also possible to specify values for other inputs:
output_data = model.execute({"height": array([20.0])})
print(output_data)

# %%
# ## Post-treatment of the results
#
# The BendingTestAnalytical provides the following outputs:
#
# - reaction_forces: a scalar value giving the reaction forces calculated at the
#   location of the load,
# - maximum_deflection: a scalar value giving the deflection of largest magnitude,
# - location_max_deflection: a scalar value giving the location of the maximum
#   deflection along the beam,
# - deflection_at_load_point: a scalar value giving the deflection at the location of
#   the load,
# - deflection_profile: the deflection of the neutral fibre along the beam,
# - position_profile_for_deflection: the sorted positions along the beam at which the
#   deflection is computed,
# - moment_profile: the bending moment at the breakpoints
#   position_profile_for_moment,
# - position_profile_for_moment: the sorted positions along the beam of the
#   breakpoints of the piecewise-linear bending moment.
#
# The value of the maximum deflection along the beam can be obtained like this:

model.get_output_data()["maximum_deflection"]


# %%
# And the outputs plotted like this:

figures = model.plot_results(save=True, show=True)

figures["deflection_profile_vs_position_profile_for_deflection"]

# %%
# And now, we want to change the support location.
# By default, it is located at both ends of the beam.
# It is now positioned at 0.3 times the half length of the beam.

output_data = model.execute({"relative_support_location": array([0.3])})

# %%
# Note that the reaction force has increased compared to the previous simulation,
# because the support are closer to the beam center.
print(output_data)

# %%
# The outputs can be plotted again. Note that the displcement curve support
# now corresponds to +/- 0.3 times the half length of the beam:

figures = model.plot_results(show=True)

figures["deflection_profile_vs_position_profile_for_deflection"]

# %%
# For a model running an external solver, the options of the job
# can be modified.
# To set the number of CPUs to 2, the following command can be used:
# ``model.set_n_cpus(2)``.
# The other basic job options are defined in the pydantic model
# ``BaseUserJobSettings()``. They are changed through the job executor of the model,
# e.g. ``model.job_executor.update_options(job_name="my_job")``.

# %%
