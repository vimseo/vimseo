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

"""Tests of the figures showing an error metric."""

from __future__ import annotations

import pytest
from gemseo.datasets.dataset import Dataset
from gemseo.datasets.io_dataset import IODataset
from numpy import array
from numpy import column_stack
from numpy import full
from numpy import isnan
from numpy import linspace
from numpy import nan
from numpy.random import default_rng
from numpy.testing import assert_allclose
from pandas import DataFrame

from vimseo.analysis_nodes.post_analysis_nodes._error_style import get_metric_label
from vimseo.analysis_nodes.post_analysis_nodes.error_map_plot import MAX_DEFAULT_INPUTS
from vimseo.analysis_nodes.post_analysis_nodes.error_map_plot import ErrorMap
from vimseo.analysis_nodes.post_analysis_nodes.predict_vs_true_plot import PredictVsTrue
from vimseo.analysis_nodes.result_visualization import create_figure

METRIC_NAME = "AbsoluteErrorMetric"


def create_error_map(inputs, errors, metric_name=METRIC_NAME, **options):
    """Create an error map from the values of the inputs and of the error."""
    dataset = Dataset()
    for name, values in inputs.items():
        dataset.add_variable(name, values, group_name=IODataset.INPUT_GROUP)
    dataset.add_variable("y", errors, group_name=metric_name)
    return create_figure(ErrorMap, dataset, metric_name, "y", **options)


def get_maps(figure):
    """Return the maps of a figure."""
    return [trace for trace in figure.data if trace.type == "heatmap"]


def test_error_map_levels(tmp_wd):
    """Check that there is a cell per tested pair of values."""
    figure = create_error_map(
        {
            "x1": array([1.0, 1.0, 2.5, 2.5, 2.5]),
            "x2": array([10.0, 20.0, 10.0, 10.0, 30.0]),
            "constant": full(5, 3.0),
            "vector": array([[0.0, i] for i in range(5)]),
        },
        array([1.0, 2.0, 3.0, 5.0, 7.0]),
    )
    (error_map,) = get_maps(figure)
    assert_allclose(error_map.z, [[1.0, 4.0], [2.0, nan], [nan, 7.0]])
    assert figure.layout.xaxis.title.text == "x1"
    assert figure.layout.xaxis.ticktext == ("1", "2.5")
    assert figure.layout.yaxis.ticktext == ("10", "20", "30")
    assert error_map.text[0][1] == "4<br>n=2"
    assert error_map.text[1][1] == "–"  # ruff: ignore[ambiguous-unicode-character-string]


@pytest.mark.parametrize(("aggregation", "expected"), [("mean", 4.0), ("max", 5.0)])
def test_error_map_aggregation(tmp_wd, aggregation, expected):
    """Check the aggregation of the errors of a same cell."""
    figure = create_error_map(
        {"x1": array([1.0, 2.0, 2.0]), "x2": array([1.0, 2.0, 2.0])},
        array([1.0, 3.0, 5.0]),
        aggregation=aggregation,
    )
    assert get_maps(figure)[0].z[1][1] == expected


def test_error_map_bins(tmp_wd):
    """Check that the inputs having many values are grouped in intervals containing
    all the samples."""
    x = linspace(100.0, 600.0, 50)
    figure = create_error_map({"x1": x, "x2": x - 350.0}, x, n_bins=5)
    (error_map,) = get_maps(figure)
    assert figure.layout.xaxis.ticktext == (
        "100–200",  # ruff: ignore[ambiguous-unicode-character-string]
        "200–300",  # ruff: ignore[ambiguous-unicode-character-string]
        "300–400",  # ruff: ignore[ambiguous-unicode-character-string]
        "400–500",  # ruff: ignore[ambiguous-unicode-character-string]
        "500–600",  # ruff: ignore[ambiguous-unicode-character-string]
    )
    assert figure.layout.yaxis.ticktext[0] == "-250 to -150"
    assert sum(cell[2] for row in error_map.customdata for cell in row) == 50
    assert isnan(error_map.z[0][1])


def test_error_map_pairs(tmp_wd):
    """Check that there is a map per pair of inputs, for a limited number of inputs."""
    n_inputs = MAX_DEFAULT_INPUTS + 1
    samples = default_rng(1).random((30, n_inputs))
    inputs = {f"x{i}": samples[:, i] for i in range(n_inputs)}
    figure = create_error_map(inputs, samples[:, 0])
    assert len(get_maps(figure)) == MAX_DEFAULT_INPUTS * (MAX_DEFAULT_INPUTS - 1) // 2
    assert f"Inputs not shown: x{n_inputs - 1}" in figure.layout.title.text

    # The selected inputs are all shown.
    figure = create_error_map(inputs, samples[:, 0], input_names=list(inputs))
    assert len(get_maps(figure)) == n_inputs * (n_inputs - 1) // 2


def test_error_map_slices(tmp_wd):
    """Check that a slice only contains the samples of its value."""
    inputs = {
        "x1": array([1.0, 2.0, 1.0, 2.0]),
        "x2": array([1.0, 2.0, 1.0, 2.0]),
        "x3": array([0.0, 0.0, 1.0, 1.0]),
    }
    figure = create_error_map(
        inputs, array([1.0, 2.0, 3.0, 4.0]), slice_input_name="x3"
    )
    maps = get_maps(figure)
    assert_allclose(maps[0].z, [[1.0, nan], [nan, 2.0]])
    assert_allclose(maps[1].z, [[3.0, nan], [nan, 4.0]])
    assert [title.text for title in figure.layout.annotations] == ["x3 = 0", "x3 = 1"]


@pytest.mark.parametrize(
    "options",
    [
        {"slice_input_name": "foo"},
        {"slice_input_name": "x3", "input_names": ["x1"]},
        {"slice_input_name": "x3"},
    ],
)
def test_error_map_invalid_slices(tmp_wd, options):
    """Check the error raised when the slices are not defined."""
    samples = default_rng(1).random((5, 4))
    with pytest.raises(ValueError, match="exactly three varying scalar inputs"):
        create_error_map(
            {f"x{i}": samples[:, i] for i in range(4)}, samples[:, 0], **options
        )


def test_error_map_without_map(tmp_wd):
    """Check that there is no figure without a pair of inputs or without error."""
    x = array([1.0, 2.0])
    assert create_error_map({"x1": x}, x) is None
    assert create_error_map({"x1": x, "x2": x}, full(2, nan)) is None


def test_error_map_null_error(tmp_wd):
    """Check the map of a null error, e.g. a model compared to itself."""
    x = array([1.0, 2.0])
    figure = create_error_map({"x1": x, "x2": x}, array([0.0, 0.0]))
    assert (figure.layout.coloraxis.cmin, figure.layout.coloraxis.cmax) == (0.0, 1.0)


def test_error_map_percent(tmp_wd):
    """Check that a relative error is shown in percent."""
    x = array([1.0, 2.0])
    figure = create_error_map(
        {"x1": x, "x2": x}, array([0.01, 0.02]), metric_name="RelativeErrorMetric"
    )
    assert_allclose(get_maps(figure)[0].z, [[1.0, nan], [nan, 2.0]])
    assert figure.layout.coloraxis.colorbar.title.text == "Relative<br>Error [%]"
    assert get_metric_label("AreaMetric") == "Area"


def create_predict_vs_true(reference, simulated, **options):
    """Create a predict-versus-true plot."""
    reference, simulated = array(reference), array(simulated)
    data = column_stack([reference, simulated, abs(simulated - reference)])
    return create_figure(
        PredictVsTrue,
        DataFrame(
            data, columns=["y{ReferenceOutputs}", "y{outputs}", f"y{{{METRIC_NAME}}}"]
        ),
        METRIC_NAME,
        "y",
        **options,
    )


def test_predict_vs_true_gap(tmp_wd):
    """Check the comparison of the gaps with the combined uncertainty."""
    figure = create_predict_vs_true(
        [10.0, 20.0],
        [11.0, 22.0],
        reference_uncertainties=[0.6, 0.6],
        simulated_uncertainties=[0.0, 0.8],
    )
    points = {trace.name: trace for trace in figure.data if trace.mode == "markers"}
    # 1 < 1.96 * 0.6 and 2 > 1.96 * 1.
    assert points["Gap within the 95% uncertainty"].x == (10.0,)
    assert points["Gap larger than the 95% uncertainty"].x == (20.0,)
    # The uncertainty of the ratio 1.1.
    ratio = points["Gap larger than the 95% uncertainty"]
    assert_allclose(ratio.y, 1.1)
    assert_allclose(ratio.error_y.array, 1.96 * (0.8**2 + (1.1 * 0.6) ** 2) ** 0.5 / 20)


@pytest.mark.parametrize(
    ("reference", "simulated", "expected_range"),
    [
        ([-10.0, -20.0], [-11.0, -19.0], (-21.0, 0.0)),
        ([10.0, 20.0], [11.0, 19.0], (0.0, 21.0)),
        ([-10.0, 10.0], [-9.0, 9.0], (-11.0, 11.0)),
        ([0.0, 20.0], [1.0, 19.0], (0.0, 21.0)),
    ],
)
def test_predict_vs_true_range(tmp_wd, reference, simulated, expected_range):
    """Check that the axes contain the values, including the negative ones."""
    layout = create_predict_vs_true(reference, simulated).layout
    assert layout.xaxis.range == pytest.approx(expected_range)
    assert layout.yaxis.range == pytest.approx(expected_range)


def test_predict_vs_true_hovering_variable(tmp_wd):
    """Check that the variable shown when hovering can be in another group."""
    figure = create_predict_vs_true(
        [10.0], [11.0], hovering_variable_name=("y", "outputs")
    )
    points = [trace for trace in figure.data if trace.mode == "markers"]
    assert points[0].customdata == (11.0,)
