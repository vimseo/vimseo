# Copyright 2021 IRT Saint Exupery, https://www.irt-saintexupery.com
#
# This program is free software; you can redistribute it and/or
# modify it under the terms of the GNU Lesser General Public
# License version 3 as published by the Free Software Foundation.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with this program; if not, write to the Free Software Foundation,
# Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301, USA.

from __future__ import annotations

import pytest
from gemseo.algos.design_space import DesignSpace
from gemseo.algos.opt.multi_start.multi_start import MultiStart
from gemseo.algos.opt.multi_start.settings.multi_start_settings import (
    MultiStart_Settings,
)
from numpy import array
from numpy import atleast_1d
from numpy import savetxt

from vimseo.analysis_nodes.calibration.calibration_metrics import (
    CalibrationMetricSettings,
)
from vimseo.analysis_nodes.calibration.calibration_step import CalibrationStep
from vimseo.analysis_nodes.calibration.calibration_step import CalibrationStepInputs
from vimseo.analysis_nodes.calibration.calibration_step import CalibrationStepSettings
from vimseo.analysis_nodes.calibration.calibration_step import _get_optimizer_settings
from vimseo.analysis_nodes.calibration.input_data import CALIBRATION_INPUT_DATA
from vimseo.api import create_model
from vimseo.io.space_io import SpaceAnalysisNodeFileIO
from vimseo.utilities.generate_validation_reference import (
    generate_reference_from_parameter_space,
)

TARGET_YOUNG_MODULUS = 2.2e5


def test_specific_settings(tmp_wd):
    """Check that prescribing when passing a specific optimizer and its settings, all
    settings are taken into account.

    Subclass MultiStart_Settings`` extends ``BaseOptimizerSettings``,
    thus the ``serialize_as_any`` option from Pydantic is mandatory,
    which is defined in [vimseo][analysis_nodes][base_settings][BaseSettings].
    """
    space_analysis_node_result = SpaceAnalysisNodeFileIO().read(
        CALIBRATION_INPUT_DATA / "experimental_space_beam_cantilever.json"
    )
    target_model = create_model("BendingTestAnalytical", "Cantilever")
    target_model.default_input_data["young_modulus"] = atleast_1d(TARGET_YOUNG_MODULUS)
    target_model.cache = None
    reference_dataset_cantilever = generate_reference_from_parameter_space(
        target_model,
        space_analysis_node_result.parameter_space,
        n_samples=6,
        as_dataset=True,
    )

    sub_optimizer_name = "NLOPT_COBYLA"
    step = CalibrationStep()
    step.execute(
        inputs=CalibrationStepInputs(
            reference_data={
                "Cantilever": reference_dataset_cantilever,
            },
        ),
        settings=CalibrationStepSettings(
            name_to_models={"Cantilever": "BendingTestAnalytical"},
            control_outputs={
                "reaction_forces": CalibrationMetricSettings(metric_name="MSE")
            },
            parameter_names=["young_modulus"],
            optimizer_name="MultiStart",
            optimizer_settings=MultiStart_Settings(
                opt_algo_name=sub_optimizer_name, max_iter=10
            ),
        ),
    )
    assert step.options["optimizer_settings"]["opt_algo_name"] == sub_optimizer_name


@pytest.fixture
def design_space() -> DesignSpace:
    """A one-dimensional design space."""
    design_space = DesignSpace()
    design_space.add_variable("x", lower_bound=0.0, upper_bound=1.0, value=0.5)
    return design_space


@pytest.mark.parametrize("n_points", [3, 6])
def test_multistart_n_start_from_custom_doe_samples(design_space, n_points):
    """Check that n_start is the number of starting points given with CustomDOE."""
    settings = MultiStart_Settings(
        doe_algo_name="CustomDOE",
        doe_algo_settings={"samples": array([[0.1 * i] for i in range(n_points)])},
    ).model_dump()
    assert settings["n_start"] == 5
    settings_ = _get_optimizer_settings("MultiStart", settings, design_space)
    assert settings_["n_start"] == n_points
    assert settings["n_start"] == 5


def test_multistart_n_start_from_custom_doe_file(tmp_wd, design_space):
    """Check that n_start is the number of starting points read from a CustomDOE file."""
    savetxt("points.csv", array([[0.1], [0.2], [0.3]]), delimiter=",")
    settings = MultiStart_Settings(
        doe_algo_name="CustomDOE", doe_algo_settings={"doe_file": "points.csv"}
    ).model_dump()
    assert _get_optimizer_settings("MultiStart", settings, design_space)["n_start"] == 3


@pytest.mark.parametrize(
    ("optimizer_name", "settings"),
    [
        ("MultiStart", MultiStart_Settings(n_start=3).model_dump()),
        ("NLOPT_COBYLA", {"max_iter": 10}),
    ],
)
def test_optimizer_settings_unchanged(design_space, optimizer_name, settings):
    """Check that the settings are unchanged without MultiStart and CustomDOE."""
    assert _get_optimizer_settings(optimizer_name, settings, design_space) == settings


@pytest.mark.parametrize(
    ("starting_points", "max_iter", "expected_max_iter"),
    [([1.95e5, 2.1e5, 2.25e5], 10, 3), ([1.95e5 + 7e3 * i for i in range(6)], 13, 2)],
)
def test_multistart_custom_doe(
    tmp_wd, monkeypatch, starting_points, max_iter, expected_max_iter
):
    """Check that MultiStart starts from every point given with CustomDOE.

    With the default ``n_start``, gemseo splits the budget over 5 starts whatever the
    number of points, so that budget is lost with 3 points and the 6th point is dropped.
    """
    sub_optimizations = []
    optimize = MultiStart._optimize

    def spy(self, data):
        sub_optimizations.append((float(data[0][0]), data[1]))
        return optimize(self, data)

    monkeypatch.setattr(MultiStart, "_optimize", spy)
    space_analysis_node_result = SpaceAnalysisNodeFileIO().read(
        CALIBRATION_INPUT_DATA / "experimental_space_beam_cantilever.json"
    )
    target_model = create_model("BendingTestAnalytical", "Cantilever")
    target_model.default_input_data["young_modulus"] = atleast_1d(TARGET_YOUNG_MODULUS)
    target_model.cache = None
    reference_dataset_cantilever = generate_reference_from_parameter_space(
        target_model,
        space_analysis_node_result.parameter_space,
        n_samples=6,
        as_dataset=True,
    )

    CalibrationStep().execute(
        inputs=CalibrationStepInputs(
            reference_data={"Cantilever": reference_dataset_cantilever},
        ),
        settings=CalibrationStepSettings(
            name_to_models={"Cantilever": "BendingTestAnalytical"},
            control_outputs={
                "reaction_forces": CalibrationMetricSettings(metric_name="MSE")
            },
            parameter_names=["young_modulus"],
            optimizer_name="MultiStart",
            optimizer_settings=MultiStart_Settings(
                opt_algo_name="NLOPT_COBYLA",
                max_iter=max_iter,
                doe_algo_name="CustomDOE",
                doe_algo_settings={"samples": array([[x] for x in starting_points])},
            ),
        ),
    )
    assert sub_optimizations == [(x, expected_max_iter) for x in starting_points]
