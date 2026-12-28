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

"""The style shared by the figures colored by an error metric."""

from __future__ import annotations

import re

COLOR_SCALE = (
    "#cce3fd",
    "#9dc8f7",
    "#6aabf1",
    "#338ced",
    "#2370cd",
    "#1757ac",
    "#0e3d7e",
)
"""The colors of an error, from a small error (light) to a large one (dark)."""

TEXT_COLOR = "#191919"
SECONDARY_COLOR = "#666666"
GRID_COLOR = "#e7e7e7"

RELATIVE_METRIC_NAMES = (
    "AbsoluteRelativeErrorP90",
    "RelativeAreaMetric",
    "RelativeErrorMetric",
    "RelativeMeanToMean",
)
"""The names of the dimensionless metrics, which are shown in percent."""


def get_metric_factor(metric_name: str) -> float:
    """Return the factor to apply to a metric to show it.

    Args:
        metric_name: The name of the metric.

    Returns:
        100 for a metric shown in percent, 1 otherwise.
    """
    return 100.0 if metric_name in RELATIVE_METRIC_NAMES else 1.0


def get_metric_label(metric_name: str) -> str:
    """Return the label of a metric, short enough for the title of a color bar.

    Args:
        metric_name: The name of the metric, e.g. ``"RelativeErrorMetric"``.

    Returns:
        The label, e.g. ``"Relative<br>Error [%]"``.
    """
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", metric_name).split()
    if len(words) > 1 and words[-1] == "Metric":
        words.pop()
    unit = " [%]" if metric_name in RELATIVE_METRIC_NAMES else ""
    return "<br>".join(words) + unit


def get_title(title: str, subtitle: str) -> dict:
    """Return the title of a figure, with a subtitle.

    Args:
        title: The title.
        subtitle: The subtitle.

    Returns:
        The plotly title.
    """
    return {
        "text": f"<b>{title}</b><br><span style='font-size:14px;"
        f"color:{SECONDARY_COLOR}'>{subtitle}</span>",
        "x": 0.02,
        "font_size": 19,
    }
