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

from typing import TYPE_CHECKING

from gemseo.datasets.io_dataset import IODataset
from gemseo.utils.directory_creator import DirectoryNamingMethod
from numpy import absolute
from numpy import array
from numpy import concatenate
from numpy import full
from numpy import hypot
from numpy import isfinite
from numpy import nan
from numpy import nanmax
from numpy import nanmin
from numpy import zeros
from plotly.subplots import make_subplots

from vimseo.analysis_nodes.base_analysis_node import BaseAnalysisNode
from vimseo.analysis_nodes.post_analysis_nodes._error_style import COLOR_SCALE
from vimseo.analysis_nodes.post_analysis_nodes._error_style import GRID_COLOR
from vimseo.analysis_nodes.post_analysis_nodes._error_style import SECONDARY_COLOR
from vimseo.analysis_nodes.post_analysis_nodes._error_style import TEXT_COLOR
from vimseo.analysis_nodes.post_analysis_nodes._error_style import get_metric_factor
from vimseo.analysis_nodes.post_analysis_nodes._error_style import get_metric_label
from vimseo.analysis_nodes.post_analysis_nodes._error_style import get_title
from vimseo.analysis_nodes.post_analysis_nodes.base_plot import Plotter
from vimseo.config.global_configuration import _configuration as config
from vimseo.utilities.datasets import GROUP_SEPARATORS

if TYPE_CHECKING:
    from pathlib import Path

    from numpy import ndarray
    from pandas import DataFrame

COVERAGE_FACTOR = 1.96
"""The number of standard deviations of an error bar: 95% of a normal distribution."""


class PredictVsTrue(Plotter):
    """A predict versus true plot.

    The left panel shows the simulated values versus the reference ones, and the right
    panel their ratio, where the small values are as readable as the large ones.
    The error bars show the uncertainties of the reference and of the simulation, when
    they are given.
    """

    def __init__(
        self,
        root_directory: str | Path = config.root_directory,
        directory_naming_method: DirectoryNamingMethod = DirectoryNamingMethod.NUMBERED,
        working_directory: str | Path = config.working_directory,
        **options,
    ):
        super().__init__(
            root_directory=root_directory,
            directory_naming_method=directory_naming_method,
            working_directory=working_directory,
            **options,
        )
        self.warning_msg = ""

    @BaseAnalysisNode._validate
    def execute(
        self,
        df: DataFrame,
        metric_name: str,
        output_name: str,
        /,
        show: bool = False,
        save: bool = True,
        file_format: str = "html",
        hovering_variable_name: str | tuple[str, str] = "",
        reference_uncertainties: ndarray | None = None,
        simulated_uncertainties: ndarray | None = None,
    ):
        """
        Args:
            df: The points, a row per point. The columns are named
                ``name{group}``, where the group is ``"ReferenceOutputs"`` for the
                reference value of the output, ``"outputs"`` for its simulated value
                and the name of the metric for its error.
            metric_name: The name of the error metric coloring the points.
            output_name: The name of the output.
            hovering_variable_name: The name of a variable shown when hovering a point,
                in the group of the metric, or its name and the name of its group.
                If empty, show the error metric.
            reference_uncertainties: The standard deviation of the reference value of
                each point. If ``None``, the reference has no error bar.
            simulated_uncertainties: The standard deviation of the simulated value of
                each point. If ``None``, the simulation has no error bar.
        """
        # TODO function to decapsulate tuple if needed
        if isinstance(hovering_variable_name, tuple):
            hovering_variable_name, hovering_group_name = hovering_variable_name
        else:
            hovering_group_name = metric_name
        hovering_variable_name = hovering_variable_name or output_name

        def get_values(name: str, group_name: str) -> ndarray:
            return df[
                f"{name}{GROUP_SEPARATORS[0]}{group_name}{GROUP_SEPARATORS[1]}"
            ].to_numpy()

        out_true = get_values(output_name, "ReferenceOutputs").astype(float)
        out_pred = get_values(output_name, IODataset.OUTPUT_GROUP).astype(float)
        errors = get_values(output_name, metric_name).astype(float)
        errors = errors * get_metric_factor(metric_name)
        hovering_values = get_values(hovering_variable_name, hovering_group_name)

        has_uncertainties = (
            reference_uncertainties is not None or simulated_uncertainties is not None
        )
        n_points = len(out_true)
        true_bars, pred_bars = (
            zeros(n_points)
            if uncertainties is None
            else COVERAGE_FACTOR * array(uncertainties, dtype=float)
            for uncertainties in (reference_uncertainties, simulated_uncertainties)
        )

        # The ratio is not defined for a null reference value.
        ratios = full(n_points, nan)
        ratio_bars = full(n_points, nan)
        is_defined = isfinite(out_true) & (absolute(out_true) > 0.0)
        ratios[is_defined] = out_pred[is_defined] / out_true[is_defined]
        # First-order propagation of the independent uncertainties.
        ratio_bars[is_defined] = hypot(
            pred_bars[is_defined], ratios[is_defined] * true_bars[is_defined]
        ) / absolute(out_true[is_defined])

        bounds = concatenate([
            [0.0],
            out_true - true_bars,
            out_true + true_bars,
            out_pred - pred_bars,
            out_pred + pred_bars,
        ])
        lower, upper = nanmin(bounds), nanmax(bounds)
        margin = 0.05 * (upper - lower) or 1.0
        # Zero is a bound of the axes, except when the values have different signs.
        axis_range = [
            lower - margin if lower < 0.0 else 0.0,
            upper + margin if upper > 0.0 else 0.0,
        ]

        figure = make_subplots(
            1, 2, column_widths=[0.52, 0.48], horizontal_spacing=0.11
        )
        abscissa = array([axis_range[0], 0.0, axis_range[1]])
        for column, identity in enumerate([abscissa, array([1.0, 1.0, 1.0])], 1):
            figure.add_scatter(
                x=concatenate([abscissa, abscissa[::-1]]),
                y=concatenate([1.1 * identity, 0.9 * identity[::-1]]),
                mode="lines",
                line_width=0,
                fill="toself",
                fillcolor="rgba(120, 120, 120, 0.13)",
                name="±10% error",
                hoverinfo="skip",
                showlegend=column == 1,
                row=1,
                col=column,
            )
            figure.add_scatter(
                x=abscissa,
                y=identity,
                mode="lines",
                line={"color": SECONDARY_COLOR, "width": 1.5},
                name="Simulated = reference",
                hoverinfo="skip",
                showlegend=column == 1,
                row=1,
                col=column,
            )

        if has_uncertainties:
            is_explained = absolute(out_pred - out_true) <= hypot(true_bars, pred_bars)
            families = [
                (is_explained, "circle", "Gap within the 95% uncertainty"),
                (~is_explained, "diamond", "Gap larger than the 95% uncertainty"),
            ]
        else:
            families = [(full(n_points, True), "circle", "Validation point")]

        def get_error_bar(bars: ndarray, is_shown: bool) -> dict:
            return {
                "type": "data",
                "array": bars,
                "visible": is_shown,
                "color": "#777777",
                "thickness": 1.5,
                "width": 4,
            }

        for is_member, symbol, name in families:
            if not is_member.any():
                continue
            style = {
                "mode": "markers",
                "name": name,
                "marker": {
                    "symbol": symbol,
                    "size": 12,
                    "color": errors[is_member],
                    "coloraxis": "coloraxis",
                    "line": {"width": 1, "color": TEXT_COLOR},
                },
                "customdata": hovering_values[is_member],
            }
            hovering_label = (
                f"{hovering_variable_name}[{hovering_group_name}]: %{{customdata}}"
                "<extra></extra>"
            )
            figure.add_scatter(
                x=out_true[is_member],
                y=out_pred[is_member],
                error_x=get_error_bar(
                    true_bars[is_member], reference_uncertainties is not None
                ),
                error_y=get_error_bar(
                    pred_bars[is_member], simulated_uncertainties is not None
                ),
                hovertemplate=f"Ref: %{{x}}<br>Sim: %{{y}}<br>{hovering_label}",
                row=1,
                col=1,
                **style,
            )
            figure.add_scatter(
                x=out_true[is_member],
                y=ratios[is_member],
                error_y=get_error_bar(ratio_bars[is_member], has_uncertainties),
                hovertemplate=f"Ref: %{{x}}<br>Sim/Ref: %{{y}}<br>{hovering_label}",
                showlegend=False,
                row=1,
                col=2,
                **style,
            )

        figure.update_xaxes(
            title_text=f"Reference {output_name}",
            range=axis_range,
            gridcolor=GRID_COLOR,
            zeroline=False,
        )
        figure.update_yaxes(
            gridcolor=GRID_COLOR, zeroline=False, automargin=True, title_standoff=15
        )
        figure.update_yaxes(
            title_text=f"Simulated {output_name}", range=axis_range, row=1, col=1
        )
        figure.update_yaxes(title_text="Simulated / reference", row=1, col=2)
        figure.update_layout(
            title=get_title(
                f"Simulation versus reference - {output_name}",
                f"Error bars: ±{COVERAGE_FACTOR} standard deviation"
                if has_uncertainties
                else "No uncertainty is known",
            ),
            width=1320,
            height=720,
            margin={"l": 90, "r": 40, "t": 100, "b": 130},
            plot_bgcolor="white",
            font={"size": 15, "color": TEXT_COLOR},
            legend={"orientation": "h", "y": -0.15, "x": 0.0},
            coloraxis={
                "colorscale": COLOR_SCALE,
                "colorbar": {
                    "title": {"text": get_metric_label(metric_name)},
                    "thickness": 16,
                    "outlinewidth": 0,
                },
            },
        )

        if self.options["save"]:
            figure.write_html(
                self.working_directory
                / f"metric_histogram_{metric_name}_{output_name}.html"
            )
        if self.options["show"]:
            figure.show()

        self.result.figure = figure
