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
from numpy.testing import assert_allclose
from pandas.testing import assert_frame_equal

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


@pytest.fixture
def sensitivity_analysis_node(parameter_space):
    model = MockModel("LC1")
    sensitivity_analysis_node = SensitivityAnalysisNode()
    sensitivity_analysis_node.execute(
        model=model,
        parameter_space=parameter_space,
        sensitivity_algo="MorrisAnalysis",
        sensitivity_settings=MorrisAnalysisSettings(n_replicates=5),
    )
    return sensitivity_analysis_node


def test_mockmodel_morris(tmp_wd, sensitivity_analysis_node):
    assert pytest.approx(
        sensitivity_analysis_node.result.indices.mu["y1"][0]["x1"], 0.01
    ) == array([0.2])


def test_hsic(tmp_wd, parameter_space):
    """Check that a HSIC sensitivity analysis can be performed."""
    model = MockModel("LC1")
    sensitivity_analysis_node = SensitivityAnalysisNode()
    sensitivity_analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(
            parameter_space=parameter_space, model=model
        ),
        settings=SensitivityAnalysisNodeSettings(sensitivity_algo="HSIC", n_samples=10),
    )
    assert sensitivity_analysis_node.result.indices.hsic["y1"][0][
        "x1"
    ] == pytest.approx(0.1138726)


@pytest.mark.parametrize(
    ("sensitivity_algo", "settings", "expected_indices"),
    [
        (
            "Morris",
            {"sensitivity_settings": MorrisAnalysisSettings(n_replicates=5)},
            {
                "attr": "mu",
                "x1": array([0.0]),
                "x3": array([0.040035, 0.043367, 0.122493]),
            },
        ),
        (
            "HSIC",
            {"n_samples": 10},
            {
                "attr": "hsic",
                "x1": array([0.00417611]),
                "x3": array([-0.00311482, -0.01120872, -0.00406003]),
            },
        ),
    ],
)
def test_sensitivity_vector_input(tmp_wd, sensitivity_algo, settings, expected_indices):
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
            sensitivity_algo=sensitivity_algo, output_names=["y4", "y5"], **settings
        ),
    )
    for name in ["x1", "x3"]:
        assert_allclose(
            getattr(sensitivity_analysis_node.result.indices, expected_indices["attr"])[
                "y4"
            ][0][name],
            expected_indices[name],
            rtol=1e-5,
        )
    sensitivity_analysis_node.save_results()
    sensitivity_analysis_node.result.plot(
        directory_path=sensitivity_analysis_node.working_directory,
        output_names=["y4"],
        save=True,
    )


def test_save_and_load_result(tmp_wd, sensitivity_analysis_node):
    """Check that a sensitivity analysis can be saved and that a new instance can be
    created and loaded from saved data.

    A plot can be generated from the new instance.
    """
    sensitivity_analysis_node.save_results()
    results = BaseAnalysisNode.load_results(
        sensitivity_analysis_node.working_directory
        / "SensitivityAnalysisNode_result.hdf5"
    )
    assert pytest.approx(results.indices.mu["y1"][0]["x1"], 0.01) == array([0.2])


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


def test_morris_prepared_doe(tmp_wd, parameter_space, sensitivity_analysis_node):
    """Check a Morris analysis from the result of a MorrisDOE prepared in advance.

    The DOE computes all the outputs of the model, including its metadata, which are
    filtered out.
    """
    doe_result = _prepare_doe(parameter_space, "MorrisDOE", 15)
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(doe_result=doe_result),
        settings=SensitivityAnalysisNodeSettings(sensitivity_algo="Morris"),
    )
    assert analysis_node.result.metadata.report["output_names"] == ["y1"]
    assert (
        analysis_node.result.metadata.report["doe_dataset_name"]
        == doe_result.dataset.name
    )
    assert analysis_node.result.variable_dimensions == {
        "x1": 1,
        "x1_maximum_only": 1,
        "y1": 1,
    }
    for name in ["x1", "x1_maximum_only"]:
        assert analysis_node.result.indices.mu["y1"][0][name] == pytest.approx(
            sensitivity_analysis_node.result.indices.mu["y1"][0][name]
        )
    analysis_node.result.analysis.compute_indices(normalize=True)


def test_morris_prepared_doe_step(tmp_wd, parameter_space):
    """Check that the relative step of a prepared MorrisDOE is read from its settings.

    The elementary effects of y1 = 2 * x1 + 5 with x1 in [-1, 1] are 4 times the step.
    """
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        doe_result=_prepare_doe(parameter_space, "MorrisDOE", 15, ["y1"], step=0.1),
        sensitivity_algo="Morris",
    )
    assert analysis_node.result.analysis.dataset.misc["step"] == pytest.approx(0.1)
    assert analysis_node.result.indices.mu_star["y1"][0]["x1"] == pytest.approx(0.4)


def test_morris_prepared_doe_missing_sample(tmp_wd, parameter_space):
    """Check that a Morris DOE with a missing sample, e.g. a failed evaluation, is
    rejected."""
    doe_result = _prepare_doe(parameter_space, "MorrisDOE", 15, ["y1"])
    doe_result.dataset = doe_result.dataset.iloc[:-1]
    with pytest.raises(
        ValueError,
        match=re.escape(
            "The Morris DOE has 14 samples, whereas its trajectories have 3 samples "
            "each; an evaluation of the model may have failed."
        ),
    ):
        SensitivityAnalysisNode().execute(
            doe_result=doe_result, sensitivity_algo="Morris"
        )


def test_morris_prepared_doe_nan_output(tmp_wd, parameter_space):
    """Check that a Morris DOE with a NaN output, e.g. a failed evaluation, is
    rejected."""
    doe_result = _prepare_doe(parameter_space, "MorrisDOE", 15, ["y1"])
    doe_result.dataset.loc[4, (IODataset.OUTPUT_GROUP, "y1", 0)] = float("nan")
    with pytest.raises(
        ValueError,
        match=re.escape(
            "The sensitivity analysis 'Morris' cannot use the samples [4] of the DOE"
        ),
    ):
        SensitivityAnalysisNode().execute(
            doe_result=doe_result, sensitivity_algo="Morris"
        )


def test_hsic_prepared_doe_nan_output(tmp_wd, parameter_space, caplog):
    """Check that a HSIC analysis removes the samples with a NaN output."""
    doe_result = _prepare_doe(parameter_space, "OT_MONTE_CARLO", 10, ["y1"])
    doe_result.dataset.loc[3, (IODataset.OUTPUT_GROUP, "y1", 0)] = float("nan")
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(doe_result=doe_result, sensitivity_algo="HSIC")
    assert len(analysis_node.result.analysis.dataset) == 9
    assert "The samples [3] of the DOE are removed" in caplog.text
    assert set(analysis_node.result.indices.hsic["y1"][0]) == {"x1", "x1_maximum_only"}


def test_hsic_prepared_doe(tmp_wd, parameter_space):
    """Check a HSIC analysis from the i.i.d. samples of a Monte Carlo sampling
    prepared in advance."""
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        doe_result=_prepare_doe(parameter_space, "OT_MONTE_CARLO", 10, ["y1"]),
        sensitivity_algo="HSIC",
    )
    assert set(analysis_node.result.indices.hsic["y1"][0]) == {"x1", "x1_maximum_only"}


@pytest.mark.parametrize(
    ("sensitivity_algo", "expected_algos"),
    [
        ("Morris", "'MorrisDOE'"),
        ("Sobol", "'OT_SOBOL_INDICES'"),
        (
            "HSIC",
            (
                "'OT_MONTE_CARLO' or 'OT_RANDOM' or 'MC' or 'OT_LHS' or 'PYDOE_LHS' or "
                "'LHS' or 'Unstructured'"
            ),
        ),
    ],
)
def test_prepared_doe_unsuitable_algo(
    tmp_wd, parameter_space, sensitivity_algo, expected_algos
):
    """Check that an analysis rejects a DOE whose algorithm is not suitable, here an
    optimized Latin Hypercube Sampling."""
    with pytest.raises(
        ValueError,
        match=re.escape(
            f"The sensitivity analysis '{sensitivity_algo}' requires the samples of a "
            f"DOE generated by {expected_algos}, "
            "whereas they were generated by 'OT_OPT_LHS'."
        ),
    ):
        SensitivityAnalysisNode().execute(
            doe_result=_prepare_doe(parameter_space, "OT_OPT_LHS", 6, ["y1"]),
            sensitivity_algo=sensitivity_algo,
        )


def test_prepared_doe_unknown_algo(tmp_wd, parameter_space):
    """Check that a DOE whose algorithm is unknown is rejected."""
    doe_result = DOEResult(
        dataset=_prepare_doe(parameter_space, "OT_MONTE_CARLO", 4, ["y1"]).dataset
    )
    with pytest.raises(ValueError, match="by an unknown DOE algorithm"):
        SensitivityAnalysisNode().execute(
            doe_result=doe_result, sensitivity_algo="HSIC"
        )


def test_no_model_nor_doe(tmp_wd):
    """Check that a model or a prepared DOE is required."""
    with pytest.raises(ValueError, match="Either a model or the result"):
        SensitivityAnalysisNode().execute(sensitivity_algo="HSIC")


def test_morris_prepared_doe_variables_not_sorted(tmp_wd):
    """Check a Morris analysis from a prepared DOE whose variables are not sorted
    alphabetically.

    The samples of the DOE are ordered like the variables of the parameter space.
    """
    parameter_space = ParameterSpace()
    for name in ["x1_maximum_only", "x1"]:
        parameter_space.add_random_variable(
            name, "OTUniformDistribution", minimum=-1.0, maximum=1.0
        )
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        doe_result=_prepare_doe(parameter_space, "MorrisDOE", 15, ["y1"]),
        sensitivity_algo="Morris",
    )
    assert analysis_node.result.indices.mu["y1"][0]["x1"] == pytest.approx(0.2)
    assert analysis_node.result.indices.mu["y1"][0]["x1_maximum_only"] == pytest.approx(
        0.0
    )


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
        sensitivity_algo="HSIC",
        n_samples=10,
        output_names=["y5"],
    )
    table = analysis_node.result.get_indices_dataframe()
    assert list(table.columns) == ["y5[0]", "y5[1]", "y5[2]"]
    assert list(table.index) == ["x3[0]", "x3[1]", "x3[2]"]
    assert table.loc["x3[1]", "y5[2]"] == pytest.approx(
        float(analysis_node.result.indices.r2_hsic["y5"][2]["x3"][1])
    )


def test_unhandled_algo(tmp_wd, parameter_space):
    """Check that a sensitivity analysis other than Morris, HSIC and Sobol' is
    rejected."""
    with pytest.raises(ValueError, match="CorrelationAnalysis is not handled"):
        SensitivityAnalysisNode().execute(
            model=MockModel("LC1"),
            parameter_space=parameter_space,
            sensitivity_algo="CorrelationAnalysis",
        )


def test_prepared_doe_missing_output(tmp_wd, parameter_space):
    """Check that the outputs of the analysis must be in the prepared DOE."""
    with pytest.raises(ValueError, match=r"The outputs \['y2'\] are missing"):
        SensitivityAnalysisNode().execute(
            doe_result=_prepare_doe(parameter_space, "OT_MONTE_CARLO", 4, ["y1"]),
            sensitivity_algo="HSIC",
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
        SensitivityAnalysisNode().execute(
            doe_result=doe_result, sensitivity_algo="HSIC", output_names=["x1"]
        )


def test_indices_dataframe_constant_output_component():
    """Check that the constant output components are not in the table."""
    table = indices_to_dataframe({"y": [{"x": array([1.0])}, None]})
    assert list(table.columns) == ["y[0]"]
    assert table.loc["x", "y[0]"] == pytest.approx(1.0)


def test_hsic_dataset(tmp_wd, parameter_space, caplog):
    """Check a HSIC analysis from samples not generated by a DOE.

    The samples are wrapped into a DOE result whose DOE algorithm is 'Unstructured',
    saved as the result of the DOE sub-analysis node.
    """
    doe_result = _prepare_doe(parameter_space, "OT_MONTE_CARLO", 10, ["y1"])
    reference = SensitivityAnalysisNode()
    reference.execute(
        inputs=SensitivityAnalysisNodeInputs(doe_result=doe_result),
        settings=SensitivityAnalysisNodeSettings(sensitivity_algo="HSIC"),
    )
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(dataset=doe_result.dataset),
        settings=SensitivityAnalysisNodeSettings(sensitivity_algo="HSIC"),
    )
    assert "which cannot be checked" in caplog.text
    assert_results_equal(
        analysis_node.result.indices.hsic, reference.result.indices.hsic
    )
    doe_analysis_node_result = analysis_node._sub_analysis_nodes[
        "DOEAnalysisNode"
    ].result
    assert doe_analysis_node_result.metadata.settings["algo"] == "Unstructured"
    analysis_node.save_results()
    assert (
        analysis_node.working_directory
        / "DOEAnalysisNode"
        / "DOEAnalysisNode_result.hdf5"
    ).is_file()


def test_morris_dataset(tmp_wd, parameter_space):
    """Check that a Morris analysis rejects samples not generated by a DOE."""
    dataset = _prepare_doe(parameter_space, "MorrisDOE", 15, ["y1"]).dataset
    with pytest.raises(
        ValueError, match="whereas they were generated by 'Unstructured'"
    ):
        SensitivityAnalysisNode().execute(
            inputs=SensitivityAnalysisNodeInputs(dataset=dataset),
            settings=SensitivityAnalysisNodeSettings(sensitivity_algo="Morris"),
        )


def test_doe_result_and_dataset(tmp_wd, parameter_space):
    """Check that a DOE result and a dataset cannot be provided together."""
    doe_result = _prepare_doe(parameter_space, "OT_MONTE_CARLO", 4, ["y1"])
    with pytest.raises(ValueError, match="cannot be provided together"):
        SensitivityAnalysisNode().execute(
            inputs=SensitivityAnalysisNodeInputs(
                doe_result=doe_result, dataset=doe_result.dataset
            ),
            settings=SensitivityAnalysisNodeSettings(sensitivity_algo="HSIC"),
        )


def test_hsic_without_n_samples(tmp_wd, parameter_space):
    """Check that a HSIC analysis sampling the model requires a number of samples."""
    with pytest.raises(ValueError, match="requires a number of samples"):
        SensitivityAnalysisNode().execute(
            inputs=SensitivityAnalysisNodeInputs(
                model=MockModel("LC1"), parameter_space=parameter_space
            ),
            settings=SensitivityAnalysisNodeSettings(sensitivity_algo="HSIC"),
        )


def test_save_generated_doe(tmp_wd, sensitivity_analysis_node):
    """Check that the DOE executed by the analysis node is saved as a sub-analysis node result."""
    doe_result = sensitivity_analysis_node._sub_analysis_nodes["DOEAnalysisNode"].result
    assert doe_result.metadata.settings["algo"] == "MorrisDOE"
    sensitivity_analysis_node.save_results()
    assert (
        sensitivity_analysis_node.working_directory
        / "DOEAnalysisNode"
        / "DOEAnalysisNode_result.hdf5"
    ).is_file()


def test_save_prepared_doe(tmp_wd, parameter_space):
    """Check that a DOE prepared in advance is saved as a sub-analysis node result."""
    doe_result = _prepare_doe(parameter_space, "OT_MONTE_CARLO", 10, ["y1"])
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(doe_result=doe_result),
        settings=SensitivityAnalysisNodeSettings(sensitivity_algo="HSIC"),
    )
    assert analysis_node._sub_analysis_nodes["DOEAnalysisNode"].result is doe_result
    analysis_node.save_results()
    assert (
        analysis_node.working_directory
        / "DOEAnalysisNode"
        / "DOEAnalysisNode_result.hdf5"
    ).is_file()


@pytest.mark.parametrize(
    ("algo", "algo_settings"),
    [("OT_LHS", {}), ("PYDOE_LHS", {}), ("LHS", {})],
)
def test_hsic_plain_lhs(tmp_wd, parameter_space, algo, algo_settings):
    """Check that a HSIC analysis accepts a Latin Hypercube Sampling that is not
    optimized."""
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(
            doe_result=_prepare_doe(parameter_space, algo, 10, ["y1"], **algo_settings)
        ),
        settings=SensitivityAnalysisNodeSettings(sensitivity_algo="HSIC"),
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
        SensitivityAnalysisNode().execute(
            inputs=SensitivityAnalysisNodeInputs(doe_result=doe_result),
            settings=SensitivityAnalysisNodeSettings(sensitivity_algo="HSIC"),
        )


def test_hsic_p_values(tmp_wd, parameter_space):
    """Check that the p-values of the HSIC analysis can be tabulated."""
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(
            doe_result=_prepare_doe(parameter_space, "OT_MONTE_CARLO", 10, ["y1"])
        ),
        settings=SensitivityAnalysisNodeSettings(sensitivity_algo="HSIC"),
    )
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


def _execute_sobol(parameter_space, **settings):
    """Execute a Sobol' analysis of MockModel, whose output is y1 = 2 * x1 + 5."""
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(
            model=MockModel("LC1"), parameter_space=parameter_space
        ),
        settings=SensitivityAnalysisNodeSettings(
            sensitivity_algo="Sobol", n_samples=80, **settings
        ),
    )
    return analysis_node


@pytest.mark.parametrize("compute_second_order", [True, False])
def test_sobol(tmp_wd, parameter_space, compute_second_order):
    """Check a Sobol' analysis sampling the model with a Sobol' DOE.

    y1 = 2 * x1 + 5 depends on x1 only.
    """
    analysis_node = _execute_sobol(
        parameter_space,
        sensitivity_settings=SobolAnalysisSettings(
            compute_second_order=compute_second_order
        ),
    )
    doe_result = analysis_node._sub_analysis_nodes["DOEAnalysisNode"].result
    assert doe_result.metadata.settings["algo"] == "OT_SOBOL_INDICES"
    assert (
        doe_result.metadata.settings["algo_settings"]["eval_second_order"]
        is compute_second_order
    )
    indices = analysis_node.result.indices
    assert indices.first["y1"][0]["x1"] == pytest.approx(0.9826431)
    assert indices.first["y1"][0]["x1_maximum_only"] == pytest.approx(
        0.00037847, abs=1e-7
    )
    assert indices.total["y1"][0]["x1"] == pytest.approx(1.00241243)
    assert bool(indices.second) is compute_second_order


def test_sobol_result(tmp_wd, parameter_space):
    """Check the tables and the figures of a Sobol' result, also once loaded."""
    analysis_node = _execute_sobol(parameter_space)
    result = analysis_node.result
    table = result.get_indices_dataframe()
    assert table.loc["x1", "y1"] == pytest.approx(0.9826431)
    assert "indices_total" in result.to_dataframes()
    figures = result.plot(save=False)
    assert set(figures) == {"radar_plot", "bar_plot", "standard_plot_y1"}
    check_result_visualization(result, "visualization")
    analysis_node.save_results()
    loaded_result = BaseAnalysisNode.load_results(
        analysis_node.working_directory / "SensitivityAnalysisNode_result.hdf5"
    )
    assert loaded_result.indices.total["y1"][0]["x1"] == pytest.approx(1.00241243)


def test_sobol_prepared_doe(tmp_wd, parameter_space):
    """Check a Sobol' analysis from the result of a Sobol' DOE prepared in advance.

    Its setting ``eval_second_order`` is read from the DOE result.
    """
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(
            doe_result=_prepare_doe(
                parameter_space,
                "OT_SOBOL_INDICES",
                80,
                ["y1"],
                eval_second_order=False,
            )
        ),
        settings=SensitivityAnalysisNodeSettings(sensitivity_algo="SobolAnalysis"),
    )
    indices = analysis_node.result.indices
    assert analysis_node.result.analysis.dataset.misc["eval_second_order"] is False
    assert indices.first["y1"][0]["x1"] == pytest.approx(0.9826431)
    assert not indices.second


def test_sobol_prepared_doe_missing_sample(tmp_wd, parameter_space):
    """Check that a Sobol' DOE with a missing sample is rejected."""
    doe_result = _prepare_doe(parameter_space, "OT_SOBOL_INDICES", 80, ["y1"])
    doe_result.dataset = doe_result.dataset.iloc[:-1]
    with pytest.raises(
        ValueError,
        match=re.escape(
            "The Sobol' DOE has 79 samples, whereas it should have a multiple of 4 "
            "samples; an evaluation of the model may have failed."
        ),
    ):
        SensitivityAnalysisNode().execute(
            doe_result=doe_result, sensitivity_algo="Sobol"
        )


def test_sobol_prepared_doe_nan_output(tmp_wd, parameter_space):
    """Check that a Sobol' DOE with a NaN output is rejected."""
    doe_result = _prepare_doe(parameter_space, "OT_SOBOL_INDICES", 80, ["y1"])
    doe_result.dataset.loc[4, (IODataset.OUTPUT_GROUP, "y1", 0)] = float("nan")
    with pytest.raises(
        ValueError,
        match=re.escape(
            "The sensitivity analysis 'Sobol' cannot use the samples [4] of the DOE"
        ),
    ):
        SensitivityAnalysisNode().execute(
            doe_result=doe_result, sensitivity_algo="Sobol"
        )


def test_sobol_dataset(tmp_wd, parameter_space):
    """Check that a Sobol' analysis rejects samples not generated by a DOE."""
    dataset = _prepare_doe(parameter_space, "OT_SOBOL_INDICES", 80, ["y1"]).dataset
    with pytest.raises(
        ValueError, match="whereas they were generated by 'Unstructured'"
    ):
        SensitivityAnalysisNode().execute(
            inputs=SensitivityAnalysisNodeInputs(dataset=dataset),
            settings=SensitivityAnalysisNodeSettings(sensitivity_algo="Sobol"),
        )


def test_sobol_without_n_samples(tmp_wd, parameter_space):
    """Check that a Sobol' analysis sampling the model requires a number of
    samples."""
    with pytest.raises(
        ValueError,
        match="The sensitivity analysis 'Sobol' requires a number of samples",
    ):
        SensitivityAnalysisNode().execute(
            inputs=SensitivityAnalysisNodeInputs(
                model=MockModel("LC1"), parameter_space=parameter_space
            ),
            settings=SensitivityAnalysisNodeSettings(sensitivity_algo="Sobol"),
        )


def test_sobol_indices_settings(tmp_wd, parameter_space):
    """Check that the settings of the Sobol' indices are passed to the analysis."""
    doe_result = _prepare_doe(parameter_space, "OT_SOBOL_INDICES", 80, ["y1"])
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(doe_result=doe_result),
        settings=SensitivityAnalysisNodeSettings(
            sensitivity_algo="Sobol",
            sensitivity_settings=SobolAnalysisSettings(algo="Jansen"),
        ),
    )
    first = analysis_node.result.indices.first["y1"][0]
    assert first["x1"] == pytest.approx(1.0)
    assert first["x1_maximum_only"] == pytest.approx(0.03307027)


def test_morris_sampling_settings(tmp_wd, parameter_space):
    """Check that the sampling settings of the Morris analysis drive its DOE.

    The elementary effects of y1 = 2 * x1 + 5 with x1 in [-1, 1] are 4 times the step.
    """
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(
            model=MockModel("LC1"), parameter_space=parameter_space
        ),
        settings=SensitivityAnalysisNodeSettings(
            sensitivity_settings=MorrisAnalysisSettings(n_replicates=3, step=0.1),
        ),
    )
    doe_result = analysis_node._sub_analysis_nodes["DOEAnalysisNode"].result
    assert len(doe_result.dataset) == 3 * (2 + 1)
    assert doe_result.metadata.settings["algo_settings"]["step"] == pytest.approx(0.1)
    assert analysis_node.result.indices.mu_star["y1"][0]["x1"] == pytest.approx(0.4)


def test_morris_normalize(tmp_wd, parameter_space, sensitivity_analysis_node):
    """Check that the Morris indices can be normalized."""
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(
            doe_result=sensitivity_analysis_node._sub_analysis_nodes[
                "DOEAnalysisNode"
            ].result
        ),
        settings=SensitivityAnalysisNodeSettings(
            sensitivity_settings=MorrisAnalysisSettings(normalize=True),
        ),
    )
    expected = sensitivity_analysis_node.result.analysis.compute_indices(normalize=True)
    assert analysis_node.result.indices.mu_star["y1"][0]["x1"] == pytest.approx(
        expected.mu_star["y1"][0]["x1"]
    )


def test_hsic_indices_settings(tmp_wd, parameter_space):
    """Check that the settings of the HSIC indices are passed to the analysis, here
    a target analysis whose output bounds select the region of interest."""
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        inputs=SensitivityAnalysisNodeInputs(
            doe_result=_prepare_doe(parameter_space, "OT_MONTE_CARLO", 10, ["y1"])
        ),
        settings=SensitivityAnalysisNodeSettings(
            sensitivity_algo="HSIC",
            sensitivity_settings=HSICAnalysisSettings(
                analysis_type="target", output_bounds={"y1": ([5.0], [8.0])}
            ),
        ),
    )
    assert set(analysis_node.result.indices.hsic["y1"][0]) == {
        "x1",
        "x1_maximum_only",
    }
    assert (
        analysis_node.result.metadata.settings["sensitivity_settings"]["analysis_type"]
        == "target"
    )


def test_default_sensitivity_settings_recorded(tmp_wd, sensitivity_analysis_node):
    """Check that the settings of the sensitivity analysis actually used are recorded
    in the metadata of the result, including the default ones."""
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(
        doe_result=sensitivity_analysis_node._sub_analysis_nodes[
            "DOEAnalysisNode"
        ].result,
        sensitivity_algo="Morris",
    )
    assert (
        analysis_node.result.metadata.settings["sensitivity_settings"]
        == MorrisAnalysisSettings().model_dump()
    )


def test_change_sensitivity_algo(tmp_wd, parameter_space):
    """Check that the default settings follow the sensitivity analysis when it changes
    between two executions of the same analysis node."""
    doe_result = _prepare_doe(parameter_space, "OT_MONTE_CARLO", 10, ["y1"])
    analysis_node = SensitivityAnalysisNode()
    analysis_node.execute(doe_result=doe_result, sensitivity_algo="HSIC")
    assert (
        analysis_node.result.metadata.settings["sensitivity_settings"]
        == HSICAnalysisSettings().model_dump()
    )
    analysis_node.execute(
        doe_result=_prepare_doe(parameter_space, "OT_SOBOL_INDICES", 80, ["y1"]),
        sensitivity_algo="Sobol",
    )
    assert (
        analysis_node.result.metadata.settings["sensitivity_settings"]
        == SobolAnalysisSettings().model_dump()
    )


@pytest.mark.parametrize(
    ("sensitivity_settings", "match"),
    [
        (
            SobolAnalysisSettings(),
            (
                "The settings of the sensitivity analysis 'Morris' must be "
                "MorrisAnalysisSettings, not SobolAnalysisSettings."
            ),
        ),
        ({"n_permutations": 10}, "Extra inputs are not permitted"),
    ],
)
def test_wrong_sensitivity_settings(sensitivity_settings, match):
    """Check that the settings must be the ones of the sensitivity analysis."""
    with pytest.raises(ValueError, match=re.escape(match)):
        SensitivityAnalysisNodeSettings(
            sensitivity_algo="Morris", sensitivity_settings=sensitivity_settings
        )


def test_sensitivity_settings_from_mapping():
    """Check that settings given as a mapping, e.g. read from a JSON file, are
    validated by the settings class of the sensitivity analysis."""
    settings = SensitivityAnalysisNodeSettings(
        sensitivity_algo="Sobol",
        sensitivity_settings={"algo": "Jansen", "compute_second_order": False},
    )
    assert settings.sensitivity_settings == SobolAnalysisSettings(
        algo="Jansen", compute_second_order=False
    )
    assert settings.model_dump()["sensitivity_settings"]["algo"] == "Jansen"
