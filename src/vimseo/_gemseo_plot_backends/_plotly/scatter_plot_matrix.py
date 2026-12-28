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
"""Scatter matrix based on plotly.

Ported from the private gemseo fork this used to depend on (which added it
directly inside ``gemseo.post.dataset.plots._plotly``), since stock gemseo
only ships a matplotlib backend for :class:`~gemseo.post.dataset.scatter_plot_matrix.ScatterMatrix`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import plotly.graph_objects as go
from gemseo.post.dataset.plots._plotly.plot import PlotlyPlot
from pandas.api.types import is_numeric_dtype

if TYPE_CHECKING:
    from plotly.graph_objs import Figure


class ScatterMatrix(PlotlyPlot):
    """Scatter matrix based on plotly.

    Only the lower half of the matrix is drawn, without its diagonal, and the variables
    taking a single value are not plotted, since they would give degenerate rows and
    columns. The points are colored by the classifier, if any, whose value is shown when
    hovering a point. Two variables are plotted as a single scatter plot.
    """

    def _create_figure(
        self,
        fig: Figure,
        classifier_column: tuple[str, str, int] | None,
    ) -> Figure:
        """
        Args:
            classifier_column: The column of the dataset used for classification,
                if any.
        """  # ruff: ignore[missing-blank-line-after-summary, multi-line-summary-first-line, missing-terminal-punctuation]
        variable_names = self._specific_settings.variable_names
        if not variable_names:
            variable_names = self._common_dataset.variable_names

        dataframe = self._common_dataset.get_view(variable_names=variable_names).copy()
        dataframe.columns = self._get_variable_names(dataframe.columns)
        varying_names = [
            name for name in dataframe.columns if dataframe[name].nunique() > 1
        ]
        if len(varying_names) > 1:
            dataframe = dataframe[varying_names]

        marker = {"size": 8, "line": {"width": 0.5, "color": "white"}}
        if classifier_column is None:
            traces = [self.__create_trace(dataframe, marker=marker, showlegend=False)]
        else:
            classifier_name = self._get_variable_names([classifier_column])[0]
            classifier = self._common_dataset.get_view(
                variable_names=[self._specific_settings.classifier]
            ).to_numpy()[:, 0]
            if is_numeric_dtype(classifier):
                marker.update(
                    color=classifier,
                    colorscale="Viridis",
                    showscale=True,
                    colorbar={"title": {"text": classifier_name, "side": "right"}},
                )
                traces = [
                    self.__create_trace(
                        dataframe,
                        marker=marker,
                        customdata=classifier,
                        hovertemplate=(
                            f"{classifier_name}: %{{customdata:.4g}}<extra></extra>"
                        ),
                        showlegend=False,
                    )
                ]
            else:
                # A categorical classifier has a trace per category.
                traces = [
                    self.__create_trace(
                        dataframe[classifier == category],
                        marker=marker,
                        name=str(category),
                        hovertemplate=f"{classifier_name}: {category}<extra></extra>",
                    )
                    for category in dict.fromkeys(classifier)
                ]

        figure = go.Figure(traces)
        figure.update_layout(
            title=self._common_settings.title,
            height=800,
            width=800,
            hovermode="closest",
            font={"size": 11},
        )
        figure.update_xaxes(nticks=5, tickfont={"size": 9}, automargin=True)
        figure.update_yaxes(nticks=5, tickfont={"size": 9}, automargin=True)
        if len(dataframe.columns) == 2:
            figure.update_layout(
                xaxis_title=dataframe.columns[0], yaxis_title=dataframe.columns[1]
            )
        return figure

    @staticmethod
    def __create_trace(dataframe, **settings) -> go.Splom | go.Scatter:
        """Create the trace plotting the columns of a dataframe.

        Args:
            dataframe: The dataframe.
            **settings: The settings of the trace.
        """
        if len(dataframe.columns) == 2:
            # Plotly fails to draw the lower half of a scatter matrix of two variables
            # without its diagonal, which is a single scatter plot.
            first, second = dataframe.columns
            return go.Scatter(
                x=dataframe[first], y=dataframe[second], mode="markers", **settings
            )
        return go.Splom(
            dimensions=[
                {"label": name, "values": dataframe[name]} for name in dataframe.columns
            ],
            # The diagonal of a single variable is its only scatter plot.
            diagonal_visible=len(dataframe.columns) == 1,
            showupperhalf=False,
            **settings,
        )
