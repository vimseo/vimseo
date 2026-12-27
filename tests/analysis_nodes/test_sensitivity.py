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

import re

import pytest
from gemseo.algos.parameter_space import ParameterSpace
from gemseo.datasets.dataset import Dataset
from gemseo.datasets.io_dataset import IODataset
from numpy import array
from pandas.testing import assert_frame_equal
from pydantic import ValidationError

from vimseo.analysis_nodes.base_analysis_node import BaseAnalysisNode
from vimseo.analysis_nodes.base_result import assert_results_equal
from vimseo.analysis_nodes.doe.doe import DOEAnalysisNode
from vimseo.analysis_nodes.doe.doe_result import DOEResult
from vimseo.analysis_nodes.sensitivity.indices import indices_to_dataframe
from vimseo.analysis_nodes.sensitivity.sensitivity import SensitivityAnalysisNode
from vimseo.analysis_nodes.sensitivity.sensitivity import SensitivityAnalysisNodeInputs
from vimseo.analysis_nodes.sensitivity.sensitivity import (
    SensitivityAnalysisNodeSettings,
)
from vimseo.analysis_nodes.sensitivity.sensitivity_result import SensitivityResult
from vimseo.analysis_nodes.sensitivity.sensitivity_settings import HSICAnalysisSettings
from vimseo.analysis_nodes.sensitivity.sensitivity_settings import (
    MorrisAnalysisSettings,
)
from vimseo.analysis_nodes.sensitivity.sensitivity_settings import SobolAnalysisSettings
from vimseo.api import create_model
from vimseo.problems.mock.mock_pre_run_post.mock_main import MockModel
from vimseo.utilities.test_utils import check_result_visualization

HSIC = HSICAnalysisSettings()

SOBOL = SobolAnalysisSettings()


@pytest.fixture
def parameter_space():
    parameter_space = ParameterSpace()
    parameter_space.add_random_variable(
        "x1", "OTUniformDistribution", size=1, minimum=-1.0, maximum=1.0
    )
    parameter_space.add_random_variable(
        "x1_maximum_only", "OTUniformDistribution", size=1, minimum=-1.0, maximum=1.0
    )
    return parameter_space


def _execute(parameter_space, sensitivity_settings, n_samples=0, model=None):
    """Execute a sensitivity analysis of MockModel, whose output is y1 = 2 * x1 + 5."""
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(
            model=model or MockModel("LC1"), parameter_space=parameter_space
        ),
        settings=SensitivityAnalysisNodeSettings(
            sensitivity_settings=sensitivity_settings, n_samples=n_samples
        ),
    )
    return analysis_node


@pytest.fixture
def sensitivity_analysis_node(parameter_space):
    """A Morris analysis of MockModel."""
    return _execute(parameter_space, MorrisAnalysisSettings())


def _get_doe_result(analysis_node):
    """Return the result of the DOE sub-analysis node."""
    return analysis_node._sub_analysis_nodes["DOEAnalysisNode"].result


def test_morris(tmp_wd, sensitivity_analysis_node):
    """Check a Morris analysis, the default one, and the result of its DOE."""
    result = sensitivity_analysis_node.result
    assert result.indices.mu["y1"][0]["x1"] == pytest.approx(0.2)
    assert result.metadata.settings["sensitivity_settings"] == (
        MorrisAnalysisSettings().model_dump()
    )
    doe_result = _get_doe_result(sensitivity_analysis_node)
    assert doe_result.metadata.settings == {
        "algo": "MorrisDOE",
        "n_samples": 5 * (2 + 1),
        "algo_settings": {"n_replicates": 5, "step": 0.05},
    }
    assert not doe_result.dataset.misc


@pytest.mark.parametrize("normalize", [False, True])
def test_morris_input_without_effect(tmp_wd, parameter_space, normalize):
    """Check that the mu_star of an input without effect is 0 and ranked last.

    y1 = 2 * x1 + 5 does not depend on x1_maximum_only.
    """
    result = _execute(
        parameter_space, MorrisAnalysisSettings(normalize=normalize)
    ).result
    mu_star = result.indices.mu_star["y1"][0]
    assert mu_star["x1"] > 0.0
    assert not mu_star["x1_maximum_only"].any()
    assert mu_star["x1_maximum_only"].shape == mu_star["x1"].shape
    # The figures are drawn by the analysis.
    assert result.analysis.sort_input_variables("y1") == ["x1", "x1_maximum_only"]


def test_morris_sampling_settings(tmp_wd, parameter_space):
    """Check that the sampling settings of the Morris analysis drive its DOE.

    The elementary effects of y1 = 2 * x1 + 5 with x1 in [-1, 1] are 4 times the step.
    """
    analysis_node = _execute(
        parameter_space, MorrisAnalysisSettings(n_replicates=3, step=0.1)
    )
    assert len(_get_doe_result(analysis_node).dataset) == 3 * (2 + 1)
    assert analysis_node.result.indices.mu_star["y1"][0]["x1"] == pytest.approx(0.4)


def test_hsic(tmp_wd, parameter_space):
    """Check a HSIC analysis sampling the model with a Monte Carlo sampling."""
    analysis_node = _execute(parameter_space, HSIC, n_samples=10)
    assert set(analysis_node.result.indices.hsic["y1"][0]) == {"x1", "x1_maximum_only"}
    assert _get_doe_result(analysis_node).metadata.settings["algo"] == "OT_MONTE_CARLO"


@pytest.mark.parametrize("compute_second_order", [True, False])
def test_sobol(tmp_wd, parameter_space, compute_second_order):
    """Check a Sobol' analysis, whose sampling settings drive its DOE.

    y1 = 2 * x1 + 5 depends on x1 only.
    """
    analysis_node = _execute(
        parameter_space,
        SobolAnalysisSettings(compute_second_order=compute_second_order),
        n_samples=80,
    )
    assert _get_doe_result(analysis_node).metadata.settings == {
        "algo": "OT_SOBOL_INDICES",
        "n_samples": 80,
        "algo_settings": {"compute_second_order": compute_second_order},
    }
    indices = analysis_node.result.indices
    assert indices.first["y1"][0]["x1"] == pytest.approx(1.0, abs=0.05)
    assert indices.first["y1"][0]["x1_maximum_only"] == pytest.approx(0.0, abs=0.05)
    assert bool(indices.second) is compute_second_order


def test_sobol_result(tmp_wd, parameter_space):
    """Check the tables and the figures of a Sobol' result, also once loaded."""
    analysis_node = _execute(parameter_space, SOBOL, n_samples=80)
    result = analysis_node.result
    table = result.get_indices_dataframe()
    assert table.loc["x1", "y1"] == pytest.approx(result.indices.first["y1"][0]["x1"])
    assert "indices_total" in result.to_dataframes()
    figures = result.plot(save=False)
    assert set(figures) == {"radar_plot", "bar_plot", "standard_plot_y1"}
    check_result_visualization(result, "visualization")


def test_simulations_linked_to_sensitivity_run(tmp_wd, parameter_space):
    """Check that the simulations run by the sensitivity analysis of GEMSEO are linked
    to the run of the analysis node."""
    model = MockModel("LC1")
    model.cache = None
    analysis_node = _execute(parameter_space, SOBOL, n_samples=8, model=model)
    assert len(analysis_node.result.metadata.simulation_run_ids) == 8


@pytest.mark.parametrize(
    ("sensitivity_settings", "settings", "expected_indices"),
    [
        (MorrisAnalysisSettings(), {}, "mu"),
        (HSIC, {"n_samples": 10}, "hsic"),
        (SOBOL, {"n_samples": 50}, "first"),
    ],
)
def test_sensitivity_vector_input(
    tmp_wd, sensitivity_settings, settings, expected_indices
):
    """Check that a sensitivity analysis can be performed on a vector input."""
    model = create_model("MockModelPersistent", "LC1")
    parameter_space = ParameterSpace()
    parameter_space.add_random_vector(
        "x3",
        "OTNormalDistribution",
        size=3,
        mu=[1.0, 1.5, 1.9],
        sigma=[0.2],
    )
    parameter_space.add_random_variable(
        "x1", "OTUniformDistribution", minimum=0.0, maximum=2.0
    )
    sensitivity_analysis_node = SensitivityAnalysisNode()
    sensitivity_analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(
            parameter_space=parameter_space, model=model
        ),
        settings=SensitivityAnalysisNodeSettings(
            sensitivity_settings=sensitivity_settings,
            output_names=["y4", "y5"],
            **settings,
        ),
    )
    result = sensitivity_analysis_node.result
    indices = getattr(result.indices, expected_indices)["y4"][0]
    assert len(indices["x1"]) == 1
    assert len(indices["x3"]) == 3
    assert result.variable_dimensions == {"x3": 3, "x1": 1, "y4": 1, "y5": 3}
    sensitivity_analysis_node.save_results()
    result.plot(
        directory_path=sensitivity_analysis_node.working_directory,
        output_names=["y4"],
        save=True,
    )


def test_plots(tmp_wd, sensitivity_analysis_node):
    sensitivity_analysis_node.result.plot(
        directory_path=sensitivity_analysis_node.working_directory,
        save=True,
        output_names=["y1"],
        standardize=True,
    )
    expected_filenames = ["bar_plot.html", "radar_plot.png", "standard_plot_y1.png"]
    for name in expected_filenames:
        assert (sensitivity_analysis_node.working_directory / name).is_file()


def test_serialization(tmp_wd, sensitivity_analysis_node):
    """Check that a SensitivityResult can be serialized to hdf5."""
    result = sensitivity_analysis_node.result
    result.to_hdf5("result.hdf5")
    serialized_result = SensitivityResult.from_hdf5("result.hdf5")
    assert_results_equal(result, serialized_result)


def test_result_of_previous_version():
    """Check that a result saved by VIMSEO 0.2, whose analysis is named by the setting
    ``sensitivity_algo`` of the analysis node, gives its main indices."""
    result = SensitivityResult(
        indices={"mu_star": {"y1": [{"x1": array([1.0])}]}},
    )
    result.metadata.settings = {"sensitivity_algo": "MorrisAnalysis"}
    assert result.get_indices_dataframe().loc["x1", "y1"] == pytest.approx(1.0)


def _prepare_doe(parameter_space, algo, n_samples, output_names=(), **algo_settings):
    """Return the result of a DOE of MockModel prepared in advance."""
    doe_analysis_node = DOEAnalysisNode()
    doe_analysis_node.execute(
        model=MockModel("LC1"),
        parameter_space=parameter_space,
        algo=algo,
        n_samples=n_samples,
        output_names=list(output_names),
        algo_settings=algo_settings,
    )
    return doe_analysis_node.result


def _execute_on_samples(doe_result=None, dataset=None, **settings):
    """Execute a sensitivity analysis on samples prepared in advance."""
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(doe_result=doe_result, dataset=dataset),
        settings=SensitivityAnalysisNodeSettings(**settings),
    )
    return analysis_node


def test_hsic_prepared_doe(tmp_wd, parameter_space):
    """Check a HSIC analysis from the i.i.d. samples of a Monte Carlo sampling
    prepared in advance, which is the result of the DOE sub-analysis node.

    The DOE computes all the outputs of the model, including its metadata, which are
    filtered out.
    """
    doe_result = _prepare_doe(parameter_space, "OT_MONTE_CARLO", 10)
    analysis_node = _execute_on_samples(doe_result, sensitivity_settings=HSIC)
    result = analysis_node.result
    assert set(result.indices.hsic["y1"][0]) == {"x1", "x1_maximum_only"}
    assert result.metadata.report["output_names"] == ["y1"]
    assert result.metadata.report["doe_dataset_name"] == doe_result.dataset.name
    assert _get_doe_result(analysis_node) is doe_result
    analysis_node.save_results()
    assert (
        analysis_node.working_directory
        / "DOEAnalysisNode"
        / "DOEAnalysisNode_result.hdf5"
    ).is_file()


def test_hsic_prepared_doe_nan_output(tmp_wd, parameter_space, caplog):
    """Check that a HSIC analysis removes the samples with a NaN output."""
    doe_result = _prepare_doe(parameter_space, "OT_MONTE_CARLO", 10, ["y1"])
    doe_result.dataset.loc[3, (IODataset.OUTPUT_GROUP, "y1", 0)] = float("nan")
    analysis_node = _execute_on_samples(doe_result, sensitivity_settings=HSIC)
    assert len(analysis_node.result.analysis.dataset) == 9
    assert "The samples [3] of the DOE are removed" in caplog.text


def test_hsic_dataset(tmp_wd, parameter_space, caplog):
    """Check a HSIC analysis from samples not generated by a DOE.

    The samples are wrapped into a DOE result whose DOE algorithm is 'Unstructured',
    the result of the DOE sub-analysis node.
    """
    doe_result = _prepare_doe(parameter_space, "OT_MONTE_CARLO", 10, ["y1"])
    reference = _execute_on_samples(doe_result, sensitivity_settings=HSIC)
    analysis_node = _execute_on_samples(
        dataset=doe_result.dataset, sensitivity_settings=HSIC
    )
    assert "which cannot be checked" in caplog.text
    assert_results_equal(
        analysis_node.result.indices.hsic, reference.result.indices.hsic
    )
    assert _get_doe_result(analysis_node).metadata.settings["algo"] == "Unstructured"


@pytest.mark.parametrize("sensitivity_settings", [MorrisAnalysisSettings(), SOBOL])
@pytest.mark.parametrize("input_name", ["doe_result", "dataset"])
def test_prepared_samples_hsic_only(
    tmp_wd, parameter_space, sensitivity_settings, input_name
):
    """Check that only the HSIC analysis uses samples prepared in advance."""
    doe_result = _prepare_doe(parameter_space, "OT_MONTE_CARLO", 4, ["y1"])
    samples = {"doe_result": doe_result, "dataset": doe_result.dataset}
    with pytest.raises(
        ValueError,
        match=re.escape(
            f"The sensitivity analysis '{sensitivity_settings.sensitivity_algo}' "
            "samples the model itself; "
            "only the HSIC analysis uses samples prepared in advance."
        ),
    ):
        _execute_on_samples(
            **{input_name: samples[input_name]},
            sensitivity_settings=sensitivity_settings,
        )


def test_prepared_doe_unsuitable_algo(tmp_wd, parameter_space):
    """Check that a HSIC analysis rejects a DOE whose algorithm is not suitable, here
    an optimized Latin Hypercube Sampling."""
    with pytest.raises(
        ValueError,
        match=re.escape(
            "The sensitivity analysis 'HSIC' requires the samples of a DOE generated "
            "by 'OT_MONTE_CARLO' or 'OT_RANDOM' or 'MC' or 'OT_LHS' or 'PYDOE_LHS' or "
            "'LHS' or 'Unstructured', whereas they were generated by 'OT_OPT_LHS'."
        ),
    ):
        _execute_on_samples(
            _prepare_doe(parameter_space, "OT_OPT_LHS", 6, ["y1"]),
            sensitivity_settings=HSIC,
        )


def test_prepared_doe_unknown_algo(tmp_wd, parameter_space):
    """Check that a DOE whose algorithm is unknown is rejected."""
    doe_result = DOEResult(
        dataset=_prepare_doe(parameter_space, "OT_MONTE_CARLO", 4, ["y1"]).dataset
    )
    with pytest.raises(ValueError, match="by an unknown DOE algorithm"):
        _execute_on_samples(doe_result, sensitivity_settings=HSIC)


@pytest.mark.parametrize("algo", ["OT_LHS", "PYDOE_LHS", "LHS"])
def test_hsic_plain_lhs(tmp_wd, parameter_space, algo):
    """Check that a HSIC analysis accepts a Latin Hypercube Sampling that is not
    optimized."""
    analysis_node = _execute_on_samples(
        _prepare_doe(parameter_space, algo, 10, ["y1"]), sensitivity_settings=HSIC
    )
    assert set(analysis_node.result.indices.hsic["y1"][0]) == {"x1", "x1_maximum_only"}


@pytest.mark.parametrize(
    ("algo", "algo_settings", "name", "value"),
    [
        ("PYDOE_LHS", {"criterion": "maximin"}, "criterion", "maximin"),
        ("LHS", {"optimization": "random-cd"}, "optimization", "random-cd"),
    ],
)
def test_hsic_optimized_lhs(tmp_wd, parameter_space, algo, algo_settings, name, value):
    """Check that a HSIC analysis rejects an optimized Latin Hypercube Sampling."""
    doe_result = _prepare_doe(parameter_space, algo, 10, ["y1"], **algo_settings)
    with pytest.raises(
        ValueError,
        match=re.escape(
            "The sensitivity analysis 'HSIC' requires a Latin Hypercube Sampling "
            f"that is not optimized, whereas the setting '{name}' of '{algo}' "
            f"is '{value}'."
        ),
    ):
        _execute_on_samples(doe_result, sensitivity_settings=HSIC)


def test_no_model_nor_doe(tmp_wd):
    """Check that a model or a prepared DOE is required."""
    with pytest.raises(ValueError, match="Either a model or the result"):
        _execute_on_samples(sensitivity_settings=HSIC)


def test_doe_result_and_dataset(tmp_wd, parameter_space):
    """Check that a DOE result and a dataset cannot be provided together."""
    doe_result = _prepare_doe(parameter_space, "OT_MONTE_CARLO", 4, ["y1"])
    with pytest.raises(ValueError, match="cannot be provided together"):
        _execute_on_samples(doe_result, doe_result.dataset, sensitivity_settings=HSIC)


def test_prepared_doe_missing_output(tmp_wd, parameter_space):
    """Check that the outputs of the analysis must be in the prepared DOE."""
    with pytest.raises(ValueError, match=r"The outputs \['y2'\] are missing"):
        _execute_on_samples(
            _prepare_doe(parameter_space, "OT_MONTE_CARLO", 4, ["y1"]),
            sensitivity_settings=HSIC,
            output_names=["y2"],
        )


def test_prepared_doe_without_output_group(tmp_wd):
    """Check that the prepared DOE must have an output group."""
    doe_result = DOEResult(
        dataset=Dataset.from_array(
            array([[0.0], [1.0]]),
            ["x1"],
            variable_names_to_group_names={"x1": IODataset.INPUT_GROUP},
        )
    )
    doe_result.metadata.settings["algo"] = "OT_MONTE_CARLO"
    with pytest.raises(ValueError, match="must have a group 'outputs'"):
        _execute_on_samples(doe_result, sensitivity_settings=HSIC, output_names=["x1"])


@pytest.mark.parametrize("sensitivity_settings", [HSIC, SOBOL])
def test_without_n_samples(tmp_wd, parameter_space, sensitivity_settings):
    """Check that the HSIC and Sobol' analyses require a number of samples."""
    with pytest.raises(
        ValueError,
        match=re.escape(
            f"The sensitivity analysis '{sensitivity_settings.sensitivity_algo}' "
            "requires a number of samples."
        ),
    ):
        _execute(parameter_space, sensitivity_settings)


def test_indices_dataframe(tmp_wd, sensitivity_analysis_node):
    """Check the table of the indices, by default the main ones."""
    result = sensitivity_analysis_node.result
    table = result.get_indices_dataframe()
    assert list(table.columns) == ["y1"]
    assert list(table.index) == ["x1", "x1_maximum_only"]
    assert table.loc["x1", "y1"] == pytest.approx(
        float(result.indices.mu_star["y1"][0]["x1"][0])
    )
    sigma = result.get_indices_dataframe("sigma")
    assert sigma.loc["x1", "y1"] == pytest.approx(
        float(result.indices.sigma["y1"][0]["x1"][0])
    )


def test_indices_dataframe_loaded_result(tmp_wd, sensitivity_analysis_node):
    """Check the table of the indices of a result loaded from the disk.

    The HDF5 serialization does not preserve the order of the inputs.
    """
    sensitivity_analysis_node.save_results()
    result = BaseAnalysisNode.load_results(
        sensitivity_analysis_node.working_directory
        / "SensitivityAnalysisNode_result.hdf5"
    )
    assert_frame_equal(
        result.get_indices_dataframe(),
        sensitivity_analysis_node.result.get_indices_dataframe(),
        check_like=True,
    )


def test_indices_dataframe_hsic_vector(tmp_wd):
    """Check the table of the main HSIC indices for vector inputs and outputs."""
    parameter_space = ParameterSpace()
    parameter_space.add_random_vector(
        "x3", "OTNormalDistribution", size=3, mu=[1.0, 1.5, 1.9], sigma=[0.2]
    )
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        model=create_model("MockModelPersistent", "LC1"),
        parameter_space=parameter_space,
        sensitivity_settings=HSIC,
        n_samples=10,
        output_names=["y5"],
    )
    table = analysis_node.result.get_indices_dataframe()
    assert list(table.columns) == ["y5[0]", "y5[1]", "y5[2]"]
    assert list(table.index) == ["x3[0]", "x3[1]", "x3[2]"]
    assert table.loc["x3[1]", "y5[2]"] == pytest.approx(
        float(analysis_node.result.indices.r2_hsic["y5"][2]["x3"][1])
    )


def test_indices_dataframe_constant_output_component():
    """Check that the constant output components are not in the table."""
    table = indices_to_dataframe({"y": [{"x": array([1.0])}, None]})
    assert list(table.columns) == ["y[0]"]
    assert table.loc["x", "y[0]"] == pytest.approx(1.0)


def test_hsic_p_values(tmp_wd, parameter_space):
    """Check that the p-values of the HSIC analysis can be tabulated."""
    analysis_node = _execute(parameter_space, HSIC, n_samples=10)
    for name in ["p_value_permutation", "p_value_asymptotic"]:
        table = analysis_node.result.get_indices_dataframe(name)
        assert list(table.index) == ["x1", "x1_maximum_only"]
        assert ((table >= 0) & (table <= 1)).all().all()


def test_result_visualization(tmp_wd, sensitivity_analysis_node):
    """Check that a sensitivity result can be visualized once loaded from a file."""
    check_result_visualization(sensitivity_analysis_node.result, "visualization")
    tables = sensitivity_analysis_node.result.to_dataframes()
    assert "indices_mu_star" in tables
    assert "y1" in tables["indices_mu_star"].columns


def test_key_values(tmp_wd, sensitivity_analysis_node):
    """The sensitivity indices summarize a sensitivity analysis."""
    result = sensitivity_analysis_node.result
    key_values = result.get_key_values()
    assert key_values["mu_star.y1.x1"] == pytest.approx(
        float(result.indices.mu_star["y1"][0]["x1"][0])
    )
    assert all(name.count(".") == 2 for name in key_values)


@pytest.mark.parametrize(
    ("settings", "sampling_settings", "indices_settings"),
    [
        (
            MorrisAnalysisSettings(normalize=True),
            {"n_replicates": 5, "step": 0.05},
            {"normalize": True},
        ),
        (
            SobolAnalysisSettings(compute_second_order=False, algo="Jansen"),
            {"compute_second_order": False},
            {
                "algo": "Jansen",
                "confidence_level": 0.95,
                "use_asymptotic_distributions": True,
                "n_replicates": 100,
            },
        ),
    ],
)
def test_sampling_and_indices_settings(settings, sampling_settings, indices_settings):
    """Check that the settings are split between the sampling of the model and the
    estimation of the indices, without the name of the analysis."""
    assert settings.get_sampling_settings() == sampling_settings
    assert settings.get_indices_settings() == indices_settings


def test_hsic_target_without_output_bounds():
    """Check that a target HSIC analysis requires output bounds."""
    with pytest.raises(ValidationError, match="requires output bounds"):
        HSICAnalysisSettings(analysis_type="target")


def test_sensitivity_settings_from_mapping():
    """Check that settings given as a mapping, e.g. read from a JSON file, are
    validated by the settings class named by their key ``sensitivity_algo``."""
    settings = SensitivityAnalysisNodeSettings(
        sensitivity_settings={"sensitivity_algo": "Sobol", "algo": "Jansen"}
    )
    assert settings.sensitivity_settings == SobolAnalysisSettings(algo="Jansen")
    assert settings.model_dump()["sensitivity_settings"]["sensitivity_algo"] == "Sobol"


@pytest.mark.parametrize(
    ("sensitivity_settings", "match"),
    [
        ({"sensitivity_algo": "Morris", "n_permutations": 10}, "Extra inputs"),
        ({"sensitivity_algo": "Correlation"}, "does not match any of the expected"),
        ({"n_replicates": 10}, "Unable to extract tag using discriminator"),
    ],
)
def test_wrong_sensitivity_settings(sensitivity_settings, match):
    """Check that settings given as a mapping must name a handled analysis and hold
    its settings only."""
    with pytest.raises(ValidationError, match=match):
        SensitivityAnalysisNodeSettings(sensitivity_settings=sensitivity_settings)
