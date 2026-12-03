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

import os
import runpy
import sys
from argparse import ArgumentParser
from pathlib import Path
from typing import TYPE_CHECKING

from vimseo.utilities.optional_dependencies import import_optional

if TYPE_CHECKING:
    from collections.abc import Sequence

PLUGIN_PATH_VARIABLE = "GEMSEO_PATH"
"""The environment variable listing the directories searched for the models."""


def main(argv: Sequence[str] | None = None) -> None:
    """Launch the dashboard exploring the results of the models and analysis nodes.

    The results are reloaded with the classes of their models: a model defined in a
    directory which is not an installed plugin is found by passing this directory with
    ``--plugin-path``, which prepends it to ``GEMSEO_PATH``. The other arguments are
    options of ``streamlit run``, e.g. ``--server.port 8502``.

    Args:
        argv: The command line arguments. If ``None``, those of the command.

    Raises:
        ImportError: If the ``dashboard`` extra is not installed.
    """
    parser = ArgumentParser(
        prog="dashboard_results",
        description="Launch the dashboard exploring the results of the models and "
        "analysis nodes; the other arguments are options of streamlit run.",
    )
    parser.add_argument(
        "--plugin-path",
        action="append",
        default=[],
        type=Path,
        metavar="DIRECTORY",
        help="A directory searched for the models, e.g. holding a package not "
        f"installed as a plugin; prepended to {PLUGIN_PATH_VARIABLE}. Repeatable.",
    )
    options, streamlit_options = parser.parse_known_args(argv)

    import_optional("streamlit", "dashboard", feature="The results dashboard")

    import vimseo.dashboards.main_dashboard.Results_Explorer as main_dashboard  # ruff: ignore[camelcase-imported-as-lowercase]

    if options.plugin_path:
        # The factories read this variable at their first use, in the Streamlit
        # session run below in this process.
        paths = [str(path.resolve()) for path in options.plugin_path]
        if current := os.environ.get(PLUGIN_PATH_VARIABLE):
            paths.append(current)
        os.environ[PLUGIN_PATH_VARIABLE] = os.pathsep.join(paths)

    sys.argv = [
        "streamlit",
        "run",
        str(Path(main_dashboard.__file__)),
        *streamlit_options,
    ]
    runpy.run_module("streamlit", run_name="__main__")


if __name__ == "__main__":
    main()
