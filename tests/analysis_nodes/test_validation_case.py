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
from gemseo.datasets.io_dataset import IODataset
from gemseo.utils.metrics.dataset_metric import DatasetMetric
from gemseo.utils.metrics.metric_factory import MetricFactory
from numpy import array
from numpy import linspace
from numpy.testing import assert_allclose

from vimseo.analysis_nodes.base_result import assert_results_equal
from vimseo.analysis_nodes.io.reader_file_dataframe import ReaderFileDataFrame
from vimseo.analysis_nodes.io.reader_file_dataframe import ReaderFileDataFrameSettings
from vimseo.analysis_nodes.validation.validation_point_result import (
    ValidationPointResult,
)
from vimseo.analysis_nodes.validation_case.validation_case import (
    DeterministicValidationCase,
)
from vimseo.analysis_nodes.validation_case.validation_case import (
    DeterministicValidationCaseInputs,
)
from vimseo.analysis_nodes.validation_case.validation_case import (
    DeterministicValidationCaseSettings,
)
from vimseo.analysis_nodes.validation_case.validation_case_result import (
    ValidationCaseResult,
)
from vimseo.api import create_model
from vimseo.problems.mock.mock_reference_data import MOCK_REFERENCE_DIR
from vimseo.storage_management.analysis_node_archive.directory_analysis_node_archive import (
    DirectoryAnalysisNodeArchive,
)
from vimseo.utilities.metrics.error_metrics import RelativeErrorMetric
from vimseo.utilities.test_utils import check_result_visualization


@pytest.fixture
def reference_data():
    """Create reference data."""
    return (
        ReaderFileDataFrame()
        .execute(
            settings=ReaderFileDataFrameSettings(
                file_name=MOCK_REFERENCE_DIR / "MockModelPersistent_LC1.csv",
                variable_names=["x3", "x1", "x2", "y4"],
                variable_names_to_group_names={
                    "x1": IODataset.INPUT_GROUP,
                    "x2": IODataset.INPUT_GROUP,
                    "x3": IODataset.INPUT_GROUP,
                    "y4": IODataset.OUTPUT_GROUP,
                },
                variable_names_to_n_components={
                    "x3": 3,
                },
            ),
        )
        .dataset
    )


@pytest.fixture
def stochastic_case_result():
    """A mock ValidationCaseResult set from stochastic validation points."""
    measured_data = IODataset.from_array(
        [[1.0, 2.0], [3.0, 4.0]],
        variable_names=["x3", "y1"],
        variable_names_to_group_names={
            "x3": IODataset.INPUT_GROUP,
            "y1": IODataset.OUTPUT_GROUP,
        },
    )
    simulated_data = IODataset.from_array(
        [[1.5, 2.5], [3.5, 4.5]],
        variable_names=["x3", "y1"],
        variable_names_to_group_names={
            "x3": IODataset.INPUT_GROUP,
            "y1": IODataset.OUTPUT_GROUP,
        },
    )
    dm = DatasetMetric(
        RelativeErrorMetric,
        variable_names=["y1"],
    )
    mean_metric = MetricFactory().create("MeanMetric", dm)

    point_1 = ValidationPointResult(
        nominal_data={
            "x1_vector": linspace(0, 1, 5),
            "x2": array([1.0]),
            "x3": 2.0,
            "x4": "foo",
        },
        measured_data=measured_data,
        simulated_data=simulated_data,
        integrated_metrics={
            "RelativeErrorMetric": {
                "y1": mean_metric.compute(measured_data, simulated_data)
            }
        },
    )
    point_1.metadata.settings["metric_names"] = ["RelativeErrorMetric"]
    point_1.metadata.report["measured_output_names"] = ["y1"]

    measured_data = IODataset.from_array(
        [[1.1, 2.1], [3.1, 4.1]],
        variable_names=["x3", "y1"],
        variable_names_to_group_names={
            "x3": IODataset.INPUT_GROUP,
            "y1": IODataset.OUTPUT_GROUP,
        },
    )
    simulated_data = IODataset.from_array(
        [[1.6, 2.6], [3.6, 4.6]],
        variable_names=["x3", "y1"],
        variable_names_to_group_names={
            "x3": IODataset.INPUT_GROUP,
            "y1": IODataset.OUTPUT_GROUP,
        },
    )

    point_2 = ValidationPointResult(
        nominal_data={
            "x1_vector": linspace(0, 1, 3),
            "x2": array([2.0]),
            "x3": 3.0,
            "x4": "bar",
        },
        measured_data=measured_data,
        simulated_data=simulated_data,
        integrated_metrics={
            "RelativeErrorMetric": {
                "y1": mean_metric.compute(measured_data, simulated_data)
            }
        },
    )
    point_2.metadata.settings["metric_names"] = ["RelativeErrorMetric"]
    point_2.metadata.report["measured_output_names"] = ["y1"]
    result = ValidationCaseResult()
    result.set_from_point_results([point_1, point_2])
    return result


@pytest.fixture
def deterministic_validation_case(reference_data):
    """A mock ValidationCase set from deterministic validation."""
    validation_case = DeterministicValidationCase()

    model = create_model("MockModelPersistent", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True

    validation_case.execute(
        inputs=DeterministicValidationCaseInputs(
            model=model, reference_data=reference_data
        ),
        settings=DeterministicValidationCaseSettings(output_names=["y4"]),
    )
    return validation_case


@pytest.mark.parametrize(
    "metric_names",
    [
        ([]),
        ([
            "RelativeErrorMetric",
        ]),
    ],
)
def test_end_to_end_deterministic_validation(tmp_wd, reference_data, metric_names):
    """Check that a sample to sample validation point computes correct error value."""
    validation_case = DeterministicValidationCase()

    model = create_model("MockModelPersistent", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True

    # TODO see how to manage nominal data for deterministic case
    settings = {"output_names": ["y4"]}
    if len(metric_names) > 0:
        settings.update({"metric_names": metric_names})

    validation_case.execute(
        inputs=DeterministicValidationCaseInputs(
            model=model, reference_data=reference_data
        ),
        settings=DeterministicValidationCaseSettings(**settings),
    )

    assert validation_case.result.element_wise_metrics.get_variable_names(
        IODataset.INPUT_GROUP
    ) == ["x1", "x2", "x3"]
    for name in metric_names:
        assert validation_case.result.element_wise_metrics.get_variable_names(name) == [
            "y4"
        ]

    assert_allclose(
        validation_case.result.element_wise_metrics
        .get_view(variable_names="y4", group_names="RelativeErrorMetric")
        .to_numpy()
        .ravel(),
        array([0.090909, 0.166667]),
        rtol=1e-5,
    )

    assert set(metric_names or validation_case.options["metric_names"]) == set(
        validation_case.result.integrated_metrics.keys()
    )

    assert validation_case.result.integrated_metrics["RelativeErrorMetric"][
        "y4"
    ] == pytest.approx(0.1287879)


def test_simulations_are_run_by_the_doe_sub_analysis_node(tmp_wd, reference_data):
    """Check that the samples are simulated by the DOE sub-analysis node, once per cache file.

    The vector input ``x3`` of the reference data has two sizes, so the two samples
    are in two cache files and simulated by two executions of the DOE sub-analysis node.
    """
    directory_archive_root = tmp_wd / "archive"
    validation_case = DeterministicValidationCase(
        archive_manager="DirectoryArchive",
        directory_archive_root=directory_archive_root,
    )
    model = create_model("MockModelPersistent", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    validation_case.execute(
        inputs=DeterministicValidationCaseInputs(
            model=model, reference_data=reference_data
        ),
        settings=DeterministicValidationCaseSettings(output_names=["y4"]),
    )

    # One archived run of the DOE sub-analysis node per cache file, child of the validation.
    runs = {
        run["analysis_node_run_id"]: run
        for run in DirectoryAnalysisNodeArchive(
            directory_archive_root
        ).search_analysis_node_runs()
    }
    child_ids = validation_case.result.metadata.child_analysis_node_run_ids
    assert len(child_ids) == 2
    assert {runs[child_id]["analysis_node_name"] for child_id in child_ids} == {
        "CustomDOEAnalysisNode"
    }
    assert all(len(runs[child_id]["simulation_run_ids"]) == 1 for child_id in child_ids)

    # The DOE sub-analysis node holds all the samples, in the order of the reference data.
    doe_result = validation_case._sub_analysis_nodes["CustomDOEAnalysisNode"].result
    assert_allclose(
        doe_result.dataset.get_view(
            group_names=IODataset.INPUT_GROUP, variable_names=["x3", "x1", "x2"]
        ).to_numpy(),
        reference_data.get_view(
            group_names=IODataset.INPUT_GROUP, variable_names=["x3", "x1", "x2"]
        ).to_numpy(),
    )
    assert_allclose(
        doe_result.dataset.get_view(
            group_names=IODataset.OUTPUT_GROUP, variable_names="y4"
        ).to_numpy(),
        validation_case.result.element_wise_metrics.get_view(
            group_names=IODataset.OUTPUT_GROUP, variable_names="y4"
        ).to_numpy(),
    )
    assert set(doe_result.metadata.simulation_run_ids) == set(
        validation_case.result.metadata.simulation_run_ids
    )


def test_validation_plots(tmp_wd, deterministic_validation_case):
    """Check that validation plots are saved on disk."""
    directory = deterministic_validation_case.working_directory
    figures = deterministic_validation_case.result.plot(
        directory_path=directory,
        metric_names=["RelativeErrorMetric"],
        output_names=["y4"],
        save=True,
    )
    expected_keys = [
        "error_scatter_matrix_RelativeErrorMetric_y4",
        "parallel_coordinates_RelativeErrorMetric_y4",
        "predict_vs_true_RelativeErrorMetric_y4",
        "error_map_RelativeErrorMetric_y4",
        "integrated_metric_bars_RelativeErrorMetric",
    ]
    assert set(figures) == set(expected_keys)
    for key in expected_keys:
        assert (directory / f"{key}.html").is_file()


def _get_error_bars(figure):
    """Return whether the reference and the simulated values have error bars."""
    points = [trace for trace in figure.data if trace.mode == "markers"]
    return points[0].error_x, points[0].error_y


def test_predict_vs_true_without_uncertainty(tmp_wd, deterministic_validation_case):
    """Check that a deterministic validation has no error bar by default."""
    figure = deterministic_validation_case.result.plot(
        metric_names=["RelativeErrorMetric"]
    )["predict_vs_true_RelativeErrorMetric_y4"]
    assert [error_bar.visible for error_bar in _get_error_bars(figure)] == [
        False,
        False,
    ]


def test_predict_vs_true_typeb_uncertainty(tmp_wd, reference_data):
    """Check that the uncertainty of the measurements gives error bars, including once
    the result is loaded from a file."""
    model = create_model("MockModelPersistent", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    result = DeterministicValidationCase().execute(
        inputs=DeterministicValidationCaseInputs(
            model=model, reference_data=reference_data
        ),
        settings=DeterministicValidationCaseSettings(
            output_names=["y4"],
            metric_names=["RelativeErrorMetric"],
            typeb_uncertainties={"y4": 0.5},
        ),
    )
    result.to_hdf5("result.hdf5")
    for case_result in [result, ValidationCaseResult.from_hdf5("result.hdf5")]:
        figure = case_result.plot()["predict_vs_true_RelativeErrorMetric_y4"]
        error_x, error_y = _get_error_bars(figure)
        assert error_x.visible
        assert_allclose(error_x.array, 1.96 * 0.5)
        assert not error_y.visible


def test_predict_vs_true_stochastic_points(tmp_wd, stochastic_case_result):
    """Check that the error bars of stochastic points combine the dispersion of their
    samples and the uncertainties given in their settings."""
    points = stochastic_case_result.stochastic_point_results
    points[0].metadata.settings["typeb_uncertainties"] = {"y1": 1.0}
    figures = stochastic_case_result.plot()
    # The inputs of the stochastic points are noisy.
    assert not any(key.startswith("error_map") for key in figures)
    error_x, error_y = _get_error_bars(
        figures["predict_vs_true_RelativeErrorMetric_y1"]
    )
    # The variance of [2, 4] is 2.
    assert_allclose(error_x.array, 1.96 * array([3.0, 2.0]) ** 0.5)
    assert_allclose(error_y.array, 1.96 * array([2.0, 2.0]) ** 0.5)


def test_to_dataframe(tmp_wd, stochastic_case_result):
    """Check that a ValidationCaseResult can export a DataFrame containing the
    nominal input variables, the simulated outputs, the reference outputs
    and the integrated metrics as outputs."""

    result = stochastic_case_result
    point_1 = result.stochastic_point_results[0]
    point_2 = result.stochastic_point_results[1]
    assert set(
        result.element_wise_metrics.get_variable_names(IODataset.INPUT_GROUP)
    ) == {"x3"}
    assert set(
        result.element_wise_metrics.get_variable_names(IODataset.OUTPUT_GROUP)
    ) == {"y1"}
    assert set(result.element_wise_metrics.get_variable_names("ReferenceInputs")) == {
        "x3"
    }
    assert set(result.element_wise_metrics.get_variable_names("ReferenceOutputs")) == {
        "y1"
    }
    # Expected value is the mean value of the input variable x3 for each point,
    # which is 2.0 for point_1 and 2.1 for point_2
    assert_allclose(
        result.element_wise_metrics
        .get_view(group_names="ReferenceInputs")
        .to_numpy()
        .ravel(),
        array([2.0, 2.1]),
    )
    assert_allclose(
        result.element_wise_metrics
        .get_view(group_names="ReferenceOutputs")
        .to_numpy()
        .ravel(),
        array([3.0, 3.1]),
    )
    assert_allclose(
        result.element_wise_metrics
        .get_view(group_names=IODataset.INPUT_GROUP)
        .to_numpy()
        .ravel(),
        array([2.5, 2.6]),
    )
    assert_allclose(
        result.element_wise_metrics
        .get_view(group_names=IODataset.OUTPUT_GROUP)
        .to_numpy()
        .ravel(),
        array([3.5, 3.6]),
    )
    assert_allclose(
        result.element_wise_metrics
        .get_view(group_names="RelativeErrorMetric")
        .to_numpy()
        .ravel(),
        array([
            point_1.integrated_metrics["RelativeErrorMetric"]["y1"],
            point_2.integrated_metrics["RelativeErrorMetric"]["y1"],
        ]),
    )
    assert set(result.integrated_metrics.keys()) == {"RelativeErrorMetric"}
    assert set(result.integrated_metrics["RelativeErrorMetric"].keys()) == {"y1"}
    assert result.integrated_metrics["RelativeErrorMetric"]["y1"] == pytest.approx(
        0.5
        * (
            point_1.integrated_metrics["RelativeErrorMetric"]["y1"]
            + point_2.integrated_metrics["RelativeErrorMetric"]["y1"]
        )
    )


def test_serialization_stochastic_result(tmp_wd, stochastic_case_result):
    """Check that a ValidationCaseResult obtained from stochastic validation points
    can be serialized to hdf5."""
    result = stochastic_case_result
    result.to_hdf5("result.hdf5")
    serialized_result = ValidationCaseResult.from_hdf5("result.hdf5")
    assert_results_equal(result, serialized_result)


def test_serialization_deterministic_result(tmp_wd, deterministic_validation_case):
    """Check that a ValidationCaseResult obtained from deterministic validation
    can be serialized to hdf5."""
    result = deterministic_validation_case.result
    result.to_hdf5("result.hdf5")
    serialized_result = ValidationCaseResult.from_hdf5("result.hdf5")
    assert_results_equal(result, serialized_result)


def test_result_visualization(tmp_wd, deterministic_validation_case):
    """Check that a validation case result can be visualized once loaded from a
    file."""
    check_result_visualization(deterministic_validation_case.result, "visualization")
    tables = deterministic_validation_case.result.to_dataframes()
    assert "integrated_metrics" in tables
    assert "element_wise_metrics" in tables


def test_key_values(tmp_wd, deterministic_validation_case):
    """The integrated metrics and the metrics of each point summarize a validation
    case."""
    result = deterministic_validation_case.result
    key_values = result.get_key_values()
    n_points = len(result.element_wise_metrics)
    for metric_name, values in result.integrated_metrics.items():
        for output_name, value in values.items():
            name = f"{metric_name}.{output_name}"
            assert key_values[name] == pytest.approx(value)
            point_values = result.element_wise_metrics.get_view(
                group_names=metric_name, variable_names=output_name
            ).to_numpy()[:, 0]
            assert [
                key_values[f"{name}.point_{i}"] for i in range(n_points)
            ] == pytest.approx(point_values)


def test_stochastic_case_has_its_own_metadata(tmp_wd):
    """Check that a case set from point results does not share the metadata of its
    first point (#121)."""
    points = [ValidationPointResult(), ValidationPointResult()]
    for i, point in enumerate(points):
        point.metadata.analysis_node_run_id = f"point_{i}"
        point.metadata.simulation_run_ids = (f"simulation_{i}", "shared_simulation")
        point.metadata.misc["analysis_node_name"] = "StochasticValidationPoint"
        point.metadata.settings["metric_names"] = ["RelativeErrorMetric"]
        point.metadata.report["measured_output_names"] = ["y1"]
        point.measured_data = IODataset.from_array(
            [[1.0, 2.0]],
            variable_names=["x3", "y1"],
            variable_names_to_group_names={
                "x3": IODataset.INPUT_GROUP,
                "y1": IODataset.OUTPUT_GROUP,
            },
        )
        point.simulated_data = point.measured_data.copy()
        point.nominal_data = {"x2": array([float(i)])}
        point.integrated_metrics = {"RelativeErrorMetric": {"y1": 0.0}}

    case = ValidationCaseResult()
    case.set_from_point_results(points)

    assert case.metadata is not points[0].metadata
    assert case.metadata.analysis_node_run_id not in {"", "point_0", "point_1"}
    assert case.metadata.child_analysis_node_run_ids == ("point_0", "point_1")
    assert case.metadata.simulation_run_ids == (
        "simulation_0",
        "shared_simulation",
        "simulation_1",
    )
    assert "analysis_node_name" not in case.metadata.misc
    assert case.metadata.settings == points[0].metadata.settings

    case.metadata.settings["metric_names"].append("AbsoluteErrorMetric")
    assert points[0].metadata.settings["metric_names"] == ["RelativeErrorMetric"]
    assert points[0].metadata.analysis_node_run_id == "point_0"


def test_str(tmp_wd, deterministic_validation_case):
    """The string of a validation case result shows its integrated metrics and all its
    element-wise metrics, without truncation."""
    result = deterministic_validation_case.result
    text = str(result)
    assert text.startswith(result.metadata.report["title"])
    assert "Model: MockModelPersistent, load case LC1" in text
    assert f"Analysis node run: {result.metadata.analysis_node_run_id}" in text
    for metric_name, values in result.integrated_metrics.items():
        assert f"   {metric_name}:" in text
        for output_name, value in values.items():
            assert f"      {output_name}: {value:.6g}" in text
    groups = result.element_wise_metrics.group_names
    assert all(group_name in text for group_name in groups)
    assert "..." not in text
    assert max(len(line) for line in text.splitlines()) <= 88
