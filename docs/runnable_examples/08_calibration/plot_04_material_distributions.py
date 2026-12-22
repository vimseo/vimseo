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
Update the distributions of a material from a calibration
=========================================================

Define a stochastic material from a parameter space holding all the types of
distributions, sample it, calibrate its properties, then update it from the calibrated
values, with or without new coefficients of variation.
"""

# %%
from __future__ import annotations

from copy import deepcopy

from gemseo.algos.opt.scipy_local.settings.lbfgsb import L_BFGS_B_Settings
from numpy import array
from numpy import linspace
from numpy import zeros
from pandas import DataFrame
from plotly.subplots import make_subplots

from vimseo.analysis_nodes.calibration.calibration_metrics import (
    CalibrationMetricSettings,
)
from vimseo.analysis_nodes.calibration.calibration_step import CalibrationStep
from vimseo.analysis_nodes.calibration.calibration_step import CalibrationStepInputs
from vimseo.analysis_nodes.calibration.calibration_step import CalibrationStepSettings
from vimseo.analysis_nodes.doe.doe import DOEAnalysisNode
from vimseo.analysis_nodes.doe.doe import DOEInputs
from vimseo.analysis_nodes.doe.doe import DOESettings
from vimseo.analysis_nodes.space.space_analysis_node import SpaceAnalysisNode
from vimseo.api import create_model
from vimseo.core.model_settings import IntegratedModelSettings
from vimseo.material.material import Material
from vimseo.material.material_property import MaterialProperty
from vimseo.material_lib import MATERIAL_LIB_DIR
from vimseo.storage_management.base_storage_manager import PersistencyPolicy

# %%
# The material
# ------------
#
# The model is an open-hole composite plate. We start from the material of its ply, and
# set the values and the bounds of a new ply. The distributions will be truncated to
# these bounds.
#
# The stresses only depend on the ratios between the moduli: ``E1`` is assumed to be
# known and remains deterministic, otherwise the moduli could not be calibrated.

material = Material.from_json(MATERIAL_LIB_DIR / "plane_orthotropic_ply.json")

NEW_PLY = {
    # name: (value, lower bound, upper bound), in MPa except nu12.
    "E1": (150000.0, 120000.0, 180000.0),
    "E2": (9000.0, 6000.0, 12000.0),
    "G12": (4800.0, 3000.0, 7000.0),
    "nu12": (0.32, 0.2, 0.45),
    "Xt": (2300.0, 1000.0, 3500.0),
    "Xc": (1400.0, 800.0, 2500.0),
}
material_relation = material.name_to_material_relation["orthotropic"]
material_relation.properties = [
    MaterialProperty(
        name=prop.name,
        description=prop.description,
        value=NEW_PLY[prop.name][0],
        lower_bound=NEW_PLY[prop.name][1],
        upper_bound=NEW_PLY[prop.name][2],
    )
    if prop.name in NEW_PLY
    else prop
    for prop in material_relation.properties
]

# %%
# The parameter space
# -------------------
#
# A parameter space is built with a ``SpaceAnalysisNode``. Each call to ``update`` adds
# a variable, here from a center value and a coefficient of variation (CoV). For the
# illustration, each property has a different type of distribution.
#
# For the normal, Weibull and exponential distributions, the center is the mean and the
# CoV is the ratio of the standard deviation to the mean.
# For the triangular and uniform ones, the CoV is the relative half-width of the
# distribution: it is defined on ``[center * (1 - cov), center * (1 + cov)]``.

DISTRIBUTION_NAMES = {
    "E2": "OTNormalDistribution",
    "G12": "OTTriangularDistribution",
    "nu12": "OTUniformDistribution",
    "Xt": "OTWeibullDistribution",
    "Xc": "OTExponentialDistribution",
}
prior_covs = {"E2": 0.05, "G12": 0.1, "nu12": 0.1, "Xt": 0.06, "Xc": 0.08}

nominal_values = material.get_values_as_dict()
space_analysis_node = SpaceAnalysisNode()
for name, distribution_name in DISTRIBUTION_NAMES.items():
    space_analysis_node.update(
        distribution_name=distribution_name,
        space_builder_name="FromCenterAndCov",
        center_values={name: nominal_values[name]},
        cov=prior_covs[name],
    )
prior_parameter_space = space_analysis_node.parameter_space
print(prior_parameter_space)

# %%
# The design space of the calibration is defined now, while the properties are still
# deterministic: their nominal values and their bounds are used. Once a property has a
# distribution, ``to_parameter_space`` returns this distribution instead, whose support
# may be narrower than the bounds.

design_space = material.to_parameter_space(variable_names=["E2", "G12", "Xt", "Xc"])
print(design_space)

# %%
# The distributions of the material are updated from the prior parameter space:

material.update_from_parameter_space(prior_parameter_space)
print(material.uncertain_variables)

# %%
# Sample the material
# -------------------
#
# The material gives back a parameter space, whose distributions are truncated to the
# bounds of the properties. It can be sampled:

samples = DataFrame(
    material.to_parameter_space().compute_samples(n_samples=1000),
    columns=material.uncertain_variables,
)
samples.describe()

# %%
# The variability of the material can also be propagated through the model, here to the
# failure criterion and to the extrema of the stress near the hole. The plate is made of
# plies at 0 degree, and the values of the new ply are the default inputs of the model.
# The grid only discretizes the stress field, these outputs are exact whatever its
# resolution: a coarse one is used.

model = create_model(
    "TanOpenHole",
    "Tension",
    model_options=IntegratedModelSettings(
        directory_archive_persistency=PersistencyPolicy.DELETE_ALWAYS,
        directory_scratch_persistency=PersistencyPolicy.DELETE_ALWAYS,
    ),
)
model.cache = None
model.default_input_data.update({
    name: array([value]) for name, value in material.get_values_as_dict().items()
})
model.default_input_data["layup"] = zeros(8)
model.default_input_data["grid_resolution"] = array([10.0])

OUTPUT_NAMES = ["sigma_xx_min", "sigma_xx_max", "crit"]
doe = DOEAnalysisNode()
doe.execute(
    inputs=DOEInputs(model=model, parameter_space=material.to_parameter_space()),
    settings=DOESettings(output_names=OUTPUT_NAMES, n_samples=30),
)
doe.result.dataset.get_view(group_names="outputs").describe()

# %%
# Calibrate the material
# ----------------------
#
# The reference data are generated by the model from target properties. They would be
# measured in practice. Two plates with different hole radii are loaded in tension, which
# gives ``Xt``, and one in compression, which gives ``Xc``. The extrema of the stress near
# the hole give ``E2`` and ``G12``.
#
# ``nu12`` has little influence on these outputs: it is not calibrated, and remains
# uncertain around its nominal value.

TARGET_VALUES = {"E2": 8200.0, "G12": 5400.0, "Xt": 2550.0, "Xc": 1550.0}

target_values = {name: array([value]) for name, value in TARGET_VALUES.items()}
rows = []
for load, radius in ((1000.0, 3.175), (1000.0, 6.0), (-1000.0, 3.175)):
    output_data = model.execute({
        "load": array([load]),
        "radius": array([radius]),
        **target_values,
    })
    rows.append({
        "load": load,
        "radius": radius,
        **{name: output_data[name][0] for name in OUTPUT_NAMES},
    })
reference_data = DataFrame(rows)
reference_data

# %%
# The properties are searched within their bounds, from their nominal values, with a
# gradient-based optimizer. The design space is the one obtained from the material before
# its distributions were defined:

calibration = CalibrationStep()
calibration.execute(
    inputs=CalibrationStepInputs(
        reference_data={"Tension": reference_data},
        design_space=design_space,
    ),
    settings=CalibrationStepSettings(
        name_to_models={"Tension": model},
        control_outputs={
            name: CalibrationMetricSettings(metric_name="RelativeMSE")
            for name in OUTPUT_NAMES
        },
        input_names=["load", "radius"],
        parameter_names=list(TARGET_VALUES),
        optimizer_name="L-BFGS-B",
        optimizer_settings=L_BFGS_B_Settings(max_iter=12),
    ),
)
posterior_parameters = calibration.result.posterior_parameters
DataFrame({
    "prior": {name: NEW_PLY[name][0] for name in TARGET_VALUES},
    "posterior": posterior_parameters,
    "target": TARGET_VALUES,
})

# %%
# Update the material from the calibrated values
# ----------------------------------------------
#
# The calibrated values are nominal values. ``update_from_dict`` sets them as the
# values of the properties, and as the new means of their distributions, which are
# scaled: their CoV is kept.
#
# ``nu12`` is not calibrated: it is not modified. Note that a uniform distribution would
# be left unchanged even if the property was calibrated, since the value of such a
# property is not its mean in general.

calibrated_material = deepcopy(material)
calibrated_material.update_from_dict(posterior_parameters)

# %%
# Update the material with new coefficients of variation
# ------------------------------------------------------
#
# When the CoV are known too, e.g. from the scatter of repeated tests, a new parameter
# space is built from the calibrated values and these CoV, in the same way as before. All
# the distributions are then defined again, including the uniform one of ``nu12``, around
# its nominal value.
#
# ``update_from_parameter_space`` only updates the distributions: the nominal values
# are updated by ``update_from_dict``.

new_covs = {"E2": 0.02, "G12": 0.05, "nu12": 0.05, "Xt": 0.03, "Xc": 0.04}

calibrated_values = calibrated_material.get_values_as_dict()
space_analysis_node = SpaceAnalysisNode()
for name, distribution_name in DISTRIBUTION_NAMES.items():
    space_analysis_node.update(
        distribution_name=distribution_name,
        space_builder_name="FromCenterAndCov",
        center_values={name: calibrated_values[name]},
        cov=new_covs[name],
    )
calibrated_parameter_space = space_analysis_node.parameter_space
print(calibrated_parameter_space)

calibrated_material_with_cov = deepcopy(calibrated_material)
calibrated_material_with_cov.update_from_parameter_space(calibrated_parameter_space)

# %%
# Compare the materials
# ---------------------
#
# The nominal value of each property is compared to the mean and to the actual CoV of
# its distribution, the standard deviation divided by the mean:

materials = {
    "prior": material,
    "calibrated": calibrated_material,
    "calibrated, new CoV": calibrated_material_with_cov,
}
rows = []
for label, material_ in materials.items():
    distributions = material_.to_parameter_space().distributions
    nominal_values = material_.get_values_as_dict()
    for name in DISTRIBUTION_NAMES:
        marginal = distributions[name].marginals[0]
        rows.append({
            "property": name,
            "material": label,
            "nominal value": nominal_values[name],
            "mean": marginal.mean,
            "CoV": marginal.standard_deviation / marginal.mean,
        })
comparison = DataFrame(rows).set_index(["property", "material"]).sort_index(level=0)
comparison

# %%
# A distribution can be plotted. For ``Xt``, the figures of the prior material, of the
# calibrated one and of the one with new CoV successively show the shift of the
# distribution by the calibration, and its narrowing with the new CoV:

for material_ in materials.values():
    material_.to_parameter_space().distributions["Xt"].marginals[0].plot()

# %%
# To compare the materials on the same axes, the probability density functions of all the
# properties can also be superimposed with Plotly. ``nu12``, which is not calibrated, is
# not shifted:

figure = make_subplots(
    rows=2,
    cols=3,
    subplot_titles=[
        f"{name} ({distribution_name[2:-12]})"
        for name, distribution_name in DISTRIBUTION_NAMES.items()
    ],
)
colors = ["gray", "royalblue", "firebrick"]
for color, (label, material_) in zip(colors, materials.items(), strict=True):
    distributions = material_.to_parameter_space().distributions
    for index, name in enumerate(DISTRIBUTION_NAMES):
        distribution = distributions[name].marginals[0].distribution
        lower = distribution.computeQuantile(0.0005)[0]
        upper = distribution.computeQuantile(0.9995)[0]
        margin = 0.05 * (upper - lower)
        x = linspace(lower - margin, upper + margin, 300)
        figure.add_scatter(
            x=x,
            y=[distribution.computePDF([value]) for value in x],
            name=label,
            legendgroup=label,
            showlegend=index == 0,
            line_color=color,
            row=index // 3 + 1,
            col=index % 3 + 1,
        )
figure.update_layout(title="Distributions of the material properties", height=700)
figure

# %%
# The calibrated material can be saved to a JSON file, and loaded by
# ``Material.from_json``:

calibrated_material_with_cov.to_json(file_name="calibrated_ply.json")
