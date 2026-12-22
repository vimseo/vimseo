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

from pathlib import Path

import plotly.io as pio
from plotly.basedatatypes import BaseFigure
from plotly.io.base_renderers import ExternalRenderer

_shown_figures = []
"""The figures shown by the current code block of an example."""


class _GalleryRenderer(ExternalRenderer):
    """A Plotly renderer recording the figures shown by ``Figure.show()``.

    The figures are inserted in the page by :func:`_plotly_scraper`, as the figures of
    matplotlib by its scraper. A mimetype renderer would print the HTML of the figure as
    raw text in the page, since the examples are not executed by IPython, and the
    default renderer outside IPython opens a browser tab.
    """

    def render(self, fig_dict):
        _shown_figures.append(fig_dict)


def _plotly_scraper(block, script, **kwargs):
    """Insert the Plotly figures shown by a code block in the page.

    A figure that is also the last expression of the code block is skipped: the gallery
    already displays it.
    """
    last_expression = script.run_vars.example_globals.get("___")
    last_figure = (
        pio.to_json(last_expression.to_dict(), validate=False)
        if isinstance(last_expression, BaseFigure)
        else None
    )
    html = [
        pio.to_html(fig_dict, full_html=False, include_plotlyjs="cdn", validate=False)
        for fig_dict in _shown_figures
        if pio.to_json(fig_dict, validate=False) != last_figure
    ]
    _shown_figures.clear()
    return "".join(
        f'\n<div class="output_subarea output_html rendered_html output_result">\n'
        f"{figure_html}\n</div>\n"
        for figure_html in html
    )


pio.renderers["mkdocs_gallery"] = _GalleryRenderer()
pio.renderers.default = "mkdocs_gallery"

file_dir_path = Path(__file__).parent
example_dir_name = "runnable_examples"
gallery_dir = file_dir_path / "generated" / example_dir_name
examples_dir = file_dir_path / example_dir_name
examples_subdirs = [
    subdir.name
    for subdir in examples_dir.iterdir()
    if (examples_dir / subdir).is_dir()
    and (examples_dir / subdir / "README.md").is_file()
]

conf = {
    "examples_dirs": [examples_dir / subdir for subdir in examples_subdirs],
    "gallery_dirs": [gallery_dir / subdir for subdir in examples_subdirs],
    "image_scrapers": ("matplotlib", _plotly_scraper),
}
