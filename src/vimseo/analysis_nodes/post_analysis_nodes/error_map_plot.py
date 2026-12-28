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

"""A map of an error metric in the space of the inputs."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from itertools import combinations
from itertools import pairwise
from math import floor
from math import log10
from typing import TYPE_CHECKING

from gemseo.datasets.io_dataset import IODataset
from numpy import array
from numpy import digitize
from numpy import full
from numpy import isfinite
from numpy import isnan
from numpy import linspace
from numpy import nan
from numpy import nanmax
from numpy import nanmin
from numpy import ones
from numpy import unique
from numpy import zeros
from plotly.subplots import make_subplots

from vimseo.analysis_nodes.base_analysis_node import BaseAnalysisNode
from vimseo.analysis_nodes.error_map_aggregation import ErrorMapAggregation
from vimseo.analysis_nodes.post_analysis_nodes._error_style import COLOR_SCALE
from vimseo.analysis_nodes.post_analysis_nodes._error_style import TEXT_COLOR
from vimseo.analysis_nodes.post_analysis_nodes._error_style import get_metric_factor
from vimseo.analysis_nodes.post_analysis_nodes._error_style import get_metric_label
from vimseo.analysis_nodes.post_analysis_nodes._error_style import get_title
from vimseo.analysis_nodes.post_analysis_nodes.base_plot import Plotter

if TYPE_CHECKING:
    from collections.abc import Sequence

    import plotly.graph_objects as go
    from gemseo.datasets.dataset import Dataset
    from numpy import ndarray

LOGGER = logging.getLogger(__name__)

MAX_DEFAULT_INPUTS = 6
"""The maximum number of inputs mapped when the inputs are not selected."""

_MAX_LEVELS = 10
"""The maximum number of distinct values of an input shown without grouping them in
intervals."""

_CELL_SIZE = 62
"""The size of a cell in pixels."""


@dataclass
class _Axis:
    """An input whose values are grouped in classes: distinct values or intervals."""

    name: str

    labels: list[str]
    """The label of each class."""

    indices: ndarray
    """The index of the class of each sample."""


def _get_edge_labels(edges: ndarray) -> list[str]:
    """Return the labels of the edges of intervals of equal width.

    Args:
        edges: The edges.

    Returns:
        The labels, with two significant digits of the width of the intervals.
    """
    decimals = max(0, 1 - floor(log10(edges[1] - edges[0])))
    return [f"{round(float(edge), decimals):.10g}" for edge in edges]


def _create_axis(name: str, values: ndarray, n_bins: int) -> _Axis:
    """Group the values of an input in classes.

    There is a class per distinct value when they are few, e.g. in a test matrix.
    Otherwise, e.g. in a Latin hypercube, the classes are intervals of equal width.

    Args:
        name: The name of the input.
        values: The value of the input for each sample.
        n_bins: The number of intervals.

    Returns:
        The axis.
    """
    # Six significant digits, so that the distinct values have distinct labels.
    labels = array([f"{value:.6g}" for value in values])
    levels = unique(labels.astype(float))
    if len(levels) <= n_bins or (
        len(levels) <= _MAX_LEVELS and 2 * len(levels) <= len(values)
    ):
        return _Axis(
            name,
            [f"{level:.6g}" for level in levels],
            levels.searchsorted(labels.astype(float)),
        )

    edges = linspace(values.min(), values.max(), n_bins + 1)
    edge_labels = _get_edge_labels(edges)
    separator = " to " if edges[0] < 0 else "–"  # ruff: ignore[ambiguous-unicode-character-string]
    return _Axis(
        name,
        [f"{lower}{separator}{upper}" for lower, upper in pairwise(edge_labels)],
        # The maximum belongs to the last interval.
        digitize(values, edges[1:-1]),
    )


def get_varying_inputs(dataset: Dataset) -> dict[str, ndarray]:
    """Return the inputs which can be the axes of an error map.

    Args:
        dataset: The dataset, with the inputs in the group ``"inputs"``.

    Returns:
        The values of the numerical scalar inputs which are not constant, bound to
        their names.
    """
    inputs = {}
    for name in dataset.get_variable_names(IODataset.INPUT_GROUP):
        values = dataset.get_view(
            group_names=IODataset.INPUT_GROUP, variable_names=name
        ).to_numpy()
        if values.shape[1] != 1:
            continue
        try:
            values = values[:, 0].astype(float)
        except (TypeError, ValueError):
            continue
        finite_values = values[isfinite(values)]
        if len({f"{value:.6g}" for value in finite_values}) > 1:
            inputs[name] = values
    return inputs


class ErrorMap(Plotter):
    """A map of an error metric in the space of the inputs.

    Each cell of a map corresponds to a pair of values, or of intervals of values, of
    two inputs, and is colored by a single error: the one of the samples located in this
    cell. The cells without sample are left empty.

    With two inputs, there is a single map. With more inputs, there is a map per pair of
    inputs, whose cells aggregate the samples whatever the values of the other inputs.
    With three inputs, the maps can instead be slices: a map of two inputs per value of
    the third one. The vector, non-numerical and constant inputs are ignored.
    """

    @BaseAnalysisNode._validate
    def execute(
        self,
        dataset: Dataset,
        metric_name: str,
        output_name: str,
        /,
        show: bool = False,
        save: bool = True,
        file_format: str = "html",
        input_names: Sequence[str] = (),
        slice_input_name: str = "",
        aggregation: ErrorMapAggregation = ErrorMapAggregation.MEAN,
        n_bins: int = 5,
    ):
        """
        Args:
            dataset: The element-wise metrics: the inputs are in the group ``"inputs"``
                and the errors in a group named after the metric.
            metric_name: The name of the error metric.
            output_name: The name of the scalar output whose error is shown.
            input_names: The names of the inputs defining the maps. If empty, use all
                the inputs, up to :data:`MAX_DEFAULT_INPUTS`.
            slice_input_name: The name of the input defining the slices.
                If empty, there is a map per pair of inputs.
            aggregation: How the errors of the samples of a same cell are aggregated.
            n_bins: The number of intervals of the inputs having many values.

        Returns:
            The result, without figure if there are less than two varying inputs.

        Raises:
            ValueError: If the slices cannot be defined from the inputs.
        """
        errors = (
            dataset
            .get_view(group_names=metric_name, variable_names=output_name)
            .to_numpy()[:, 0]
            .astype(float)
        ) * get_metric_factor(metric_name)
        inputs = get_varying_inputs(dataset)
        hidden_names = []
        if input_names:
            selected_names = [*input_names]
            if slice_input_name and slice_input_name not in selected_names:
                selected_names.append(slice_input_name)
            inputs = {name: inputs[name] for name in selected_names if name in inputs}
        elif not slice_input_name:
            hidden_names = list(inputs)[MAX_DEFAULT_INPUTS:]
            for name in hidden_names:
                del inputs[name]

        if slice_input_name and (slice_input_name not in inputs or len(inputs) != 3):
            msg = (
                "The slices of an error map need exactly three varying scalar inputs "
                f"including {slice_input_name!r}, but the inputs are {list(inputs)}: "
                "select them with input_names."
            )
            raise ValueError(msg)

        if len(inputs) < 2:
            LOGGER.info(
                "The map of %s for %s needs at least two varying scalar inputs.",
                metric_name,
                output_name,
            )
            return

        is_valid = isfinite(errors)
        for values in inputs.values():
            is_valid &= isfinite(values)
        if not is_valid.any():
            LOGGER.info("There is no finite %s for %s.", metric_name, output_name)
            return
        errors = errors[is_valid]
        axes = {
            name: _create_axis(name, values[is_valid], n_bins)
            for name, values in inputs.items()
        }

        # The maps, bound to their row and column.
        maps = {}
        if slice_input_name:
            slice_axis = axes.pop(slice_input_name)
            x_axis, y_axis = axes.values()
            n_rows, n_columns = 1, len(slice_axis.labels)
            for index in range(n_columns):
                maps[1, index + 1] = (
                    x_axis,
                    y_axis,
                    *self._aggregate(
                        x_axis,
                        y_axis,
                        errors,
                        slice_axis.indices == index,
                        aggregation,
                    ),
                )
            subplot_titles = [
                f"{slice_input_name} = {label}" for label in slice_axis.labels
            ]
        else:
            n_rows = n_columns = len(axes) - 1
            subplot_titles = None
            for (column, x_axis), (row, y_axis) in combinations(
                enumerate(axes.values()), 2
            ):
                maps[row, column + 1] = (
                    x_axis,
                    y_axis,
                    *self._aggregate(
                        x_axis, y_axis, errors, ones(len(errors), bool), aggregation
                    ),
                )

        figure = self._draw(maps, n_rows, n_columns, subplot_titles)
        subtitle = (
            "Each cell: one sample"
            if all(counts.max() <= 1 for *_, counts in maps.values())
            else f"Each cell: {aggregation} over its samples"
        )
        if n_rows > 1:
            subtitle += ", whatever the other inputs"
        subtitle += f"; {len(errors)} samples"
        if hidden_names:
            subtitle += f"<br>Inputs not shown: {', '.join(hidden_names)}"
            LOGGER.warning(
                "The map of %s for %s only shows the inputs %s: "
                "use the setting input_names to select other inputs.",
                metric_name,
                output_name,
                list(inputs),
            )
        figure.update_layout(
            title=get_title(f"{metric_name} of {output_name}", subtitle),
            coloraxis_colorbar_title_text=get_metric_label(metric_name),
        )

        if self.options["save"]:
            figure.write_html(
                self.working_directory / f"error_map_{metric_name}_{output_name}.html"
            )
        if self.options["show"]:
            figure.show()

        self.result.figure = figure

    @staticmethod
    def _aggregate(
        x_axis: _Axis,
        y_axis: _Axis,
        errors: ndarray,
        is_selected: ndarray,
        aggregation: ErrorMapAggregation,
    ) -> tuple[ndarray, ndarray]:
        """Compute the error of each cell of a map.

        Args:
            x_axis: The input in abscissa.
            y_axis: The input in ordinate.
            errors: The error of each sample.
            is_selected: Whether each sample belongs to the map.
            aggregation: How the errors of the samples of a same cell are aggregated.

        Returns:
            The errors, NaN for the cells without sample, and the numbers of samples.
        """
        shape = (len(y_axis.labels), len(x_axis.labels))
        values = full(shape, nan)
        counts = zeros(shape, int)
        for row in range(shape[0]):
            for column in range(shape[1]):
                cell_errors = errors[
                    is_selected & (y_axis.indices == row) & (x_axis.indices == column)
                ]
                counts[row, column] = cell_errors.size
                if cell_errors.size:
                    values[row, column] = (
                        cell_errors.max()
                        if aggregation == ErrorMapAggregation.MAX
                        else cell_errors.mean()
                    )
        return values, counts

    @staticmethod
    def _draw(
        maps: dict[tuple[int, int], tuple[_Axis, _Axis, ndarray, ndarray]],
        n_rows: int,
        n_columns: int,
        subplot_titles: list[str] | None,
    ) -> go.Figure:
        """Draw the maps, with a common color scale.

        Args:
            maps: The axes, errors and numbers of samples of the maps,
                bound to their row and column.
            n_rows: The number of rows of maps.
            n_columns: The number of columns of maps.
            subplot_titles: The titles of the maps, if any.

        Returns:
            The figure.
        """
        width = n_columns * max(
            320, *(_CELL_SIZE * len(x_axis.labels) for x_axis, *_ in maps.values())
        )
        height = n_rows * max(
            260, *(_CELL_SIZE * len(y_axis.labels) for _, y_axis, *_ in maps.values())
        )
        if len(maps) == 1:
            width, height = 1.6 * width, 1.6 * height

        figure = make_subplots(
            n_rows,
            n_columns,
            horizontal_spacing=min(0.04, 0.2 / n_columns),
            vertical_spacing=min(0.05, 0.2 / n_rows),
            subplot_titles=subplot_titles,
        )
        # The number of samples is written in the cells of a single map only,
        # by lack of place. It is always shown when hovering a cell.
        has_counts = len(maps) == 1 and any(
            counts.max() > 1 for *_, counts in maps.values()
        )
        for (row, column), (x_axis, y_axis, values, counts) in maps.items():
            texts = [
                [
                    "–"  # ruff: ignore[ambiguous-unicode-character-string]
                    if isnan(value)
                    else f"{value:.{2 if abs(value) < 10 else 3}g}"
                    + (f"<br>n={count}" if has_counts else "")
                    for value, count in zip(value_row, count_row, strict=True)
                ]
                for value_row, count_row in zip(values, counts, strict=True)
            ]
            figure.add_heatmap(
                z=values,
                # Integer coordinates: labels looking like numbers would otherwise be
                # located at these numbers.
                x=list(range(len(x_axis.labels))),
                y=list(range(len(y_axis.labels))),
                customdata=[
                    [
                        [x_label, y_label, count]
                        for x_label, count in zip(x_axis.labels, count_row, strict=True)
                    ]
                    for y_label, count_row in zip(y_axis.labels, counts, strict=True)
                ],
                text=texts,
                texttemplate="%{text}",
                hovertemplate=f"{x_axis.name}: %{{customdata[0]}}<br>"
                f"{y_axis.name}: %{{customdata[1]}}<br>"
                "Error: %{z:.4g}<br>Samples: %{customdata[2]}<extra></extra>",
                hoverongaps=False,
                xgap=2,
                ygap=2,
                coloraxis="coloraxis",
                row=row,
                col=column,
            )
            figure.update_xaxes(
                title_text=x_axis.name if row == n_rows else None,
                showticklabels=row == n_rows,
                tickvals=list(range(len(x_axis.labels))),
                ticktext=x_axis.labels,
                range=[-0.5, len(x_axis.labels) - 0.5],
                row=row,
                col=column,
            )
            figure.update_yaxes(
                title_text=y_axis.name if column == 1 else None,
                showticklabels=column == 1,
                tickvals=list(range(len(y_axis.labels))),
                ticktext=y_axis.labels,
                range=[-0.5, len(y_axis.labels) - 0.5],
                row=row,
                col=column,
            )

        all_values = [values for *_, values, _ in maps.values()]
        minimum = min(nanmin(v) for v in all_values if isfinite(v).any())
        maximum = max(nanmax(v) for v in all_values if isfinite(v).any())
        figure.update_xaxes(showgrid=False, zeroline=False)
        figure.update_yaxes(
            showgrid=False, zeroline=False, automargin=True, title_standoff=15
        )
        # The half of the matrix without map is hidden.
        for row in range(1, n_rows + 1):
            for column in range(1, n_columns + 1):
                if (row, column) not in maps:
                    figure.update_xaxes(visible=False, row=row, col=column)
                    figure.update_yaxes(visible=False, row=row, col=column)
        figure.update_layout(
            width=int(width) + 240,
            height=int(height) + 220,
            margin={"l": 100, "r": 40, "t": 130, "b": 90},
            plot_bgcolor="white",
            font={"size": 14, "color": TEXT_COLOR},
            coloraxis={
                "colorscale": COLOR_SCALE,
                "cmin": min(0.0, minimum),
                "cmax": maximum or 1.0,
                "colorbar": {"thickness": 16, "outlinewidth": 0},
            },
        )
        return figure
