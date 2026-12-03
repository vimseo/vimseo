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

"""Tests of the command ``dashboard_results``."""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path

import pytest

import vimseo.dashboards.main_dashboard.Results_Explorer as main_dashboard  # ruff: ignore[camelcase-imported-as-lowercase]
from vimseo.dashboards.main_dashboard.entry_point import PLUGIN_PATH_VARIABLE
from vimseo.dashboards.main_dashboard.entry_point import main

pytest.importorskip("streamlit")

SCRIPT = str(Path(main_dashboard.__file__))


@pytest.fixture
def streamlit_argv(monkeypatch) -> list[list[str]]:
    """The command lines of ``streamlit``, which is not launched."""
    calls = []
    monkeypatch.setattr(sys, "argv", ["dashboard_results"])
    monkeypatch.setattr(
        runpy, "run_module", lambda *_, **__: calls.append(list(sys.argv))
    )
    monkeypatch.delenv(PLUGIN_PATH_VARIABLE, raising=False)
    return calls


def test_without_argument(streamlit_argv):
    """Without argument, the search path of the models is left unchanged."""
    main([])
    assert streamlit_argv == [["streamlit", "run", SCRIPT]]
    assert PLUGIN_PATH_VARIABLE not in os.environ


def test_plugin_paths(tmp_path, monkeypatch, streamlit_argv):
    """The plugin paths are absolute and prepended to the existing search path."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(PLUGIN_PATH_VARIABLE, "existing")
    main(["--plugin-path", "a", "--plugin-path", str(tmp_path / "b")])
    assert os.environ[PLUGIN_PATH_VARIABLE] == os.pathsep.join([
        str(tmp_path / "a"),
        str(tmp_path / "b"),
        "existing",
    ])
    assert streamlit_argv == [["streamlit", "run", SCRIPT]]


def test_streamlit_options(streamlit_argv):
    """The other arguments are passed on to ``streamlit run``."""
    main(["--server.port", "8502", "--plugin-path", "a"])
    assert streamlit_argv == [["streamlit", "run", SCRIPT, "--server.port", "8502"]]
