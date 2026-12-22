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
from plotly.io.base_renderers import ExternalRenderer


class _NoShowRenderer(ExternalRenderer):
    """A Plotly renderer for which ``Figure.show()`` does nothing.

    The gallery displays a figure that is the last expression of a cell, through its
    ``_repr_html_``. A mimetype renderer would make ``show()`` print the HTML of the
    figure as raw text in the page, since the examples are not executed by IPython,
    and the default renderer outside IPython opens a browser tab.
    """

    def render(self, fig_dict):
        pass


pio.renderers["mkdocs_gallery"] = _NoShowRenderer()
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
}
