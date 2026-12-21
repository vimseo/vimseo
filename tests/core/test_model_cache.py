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

import pytest
from gemseo.caches.hdf5_cache import HDF5Cache
from gemseo.core.discipline import Discipline
from numpy import array
from numpy import ndarray
from numpy.testing import assert_array_equal

from vimseo.core.base_discipline_model import BaseDisciplineModel
from vimseo.core.model_cache import _JSON_PREFIX
from vimseo.core.model_cache import ModelCache
from vimseo.utilities.cache_viewer import cache_viewer

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.fast


class _SolverDiscipline(Discipline):
    """A discipline with a string input, counting its executions."""

    n_runs = 0

    def __init__(self) -> None:
        super().__init__()
        data = {"x": array([1.0]), "solver": array(["2023"])}
        self.input_grammar.update_from_data(data)
        self.output_grammar.update_from_data({"y": array([1.0])})
        self.default_input_data = data

    def _run(self, input_data):
        type(self).n_runs += 1
        return {"y": input_data["x"] * int(input_data["solver"][0][:4])}


class _SolverModel(BaseDisciplineModel):
    """A model with a string input."""

    _DISCIPLINE = _SolverDiscipline()
    _EXPECTED_LOAD_CASE = "Dummy"


@pytest.fixture
def cache_path(tmp_path) -> Path:
    """The path to the file of a cache."""
    return tmp_path / "cache.hdf"


def _assert_same_value(value, expected_value) -> None:
    """Check the type and the value of a variable."""
    assert type(value) is type(expected_value)
    if isinstance(expected_value, ndarray):
        assert_array_equal(value, expected_value)
        assert value.dtype.kind == expected_value.dtype.kind
    else:
        assert value == expected_value


@pytest.mark.parametrize(
    "value",
    [
        array([1.0, 2.0]),
        array([1, 2]),
        array([True]),
        array(["2023"]),
        array([""]),
        array(["C:\\études\\1", "plain"]),
        array([["é", "b"], ["c", "d"]]),
        array([f"{_JSON_PREFIX}x"]),
        {"b": 1, "a": {"é": [1.5, "x", True, None]}},
    ],
)
def test_round_trip(cache_path, value):
    """Check that any value is found, and read back unchanged by a new cache."""
    data = {"x": array([1.0]), "value": value}
    ModelCache(hdf_file_path=cache_path).cache_outputs(data, data)

    cache = ModelCache(hdf_file_path=cache_path)
    assert len(cache) == 1
    for entry in (cache[data], cache.last_entry, *cache.get_all_entries()):
        _assert_same_value(entry.inputs["value"], value)
        _assert_same_value(entry.outputs["value"], value)


@pytest.mark.parametrize(
    ("value", "equal_value"),
    [
        (array(["2023"]), array(["2023", "2024.1"])[:1]),
        (array(["2023", "2024.1"])[:1], array(["2023"])),
        (array(["2023"]), array(["2023"], dtype=object)),
        ({"a": 1, "b": 2}, {"b": 2, "a": 1}),
        ({"a": array([1.0, 2.0])}, {"a": [1.0, 2.0]}),
    ],
)
def test_equal_values_share_an_entry(cache_path, value, equal_value):
    """Check that equal values are the same key, even when read from the file."""
    ModelCache(hdf_file_path=cache_path).cache_outputs(
        {"v": value}, {"y": array([1.0])}
    )
    cache = ModelCache(hdf_file_path=cache_path)
    assert cache[{"v": equal_value}].outputs
    cache.cache_outputs({"v": equal_value}, {"y": array([1.0])})
    assert len(cache) == 1


@pytest.mark.parametrize(
    ("value", "other_value"),
    [(array(["2023"]), array(["2024"])), ({"a": 1}, {"a": 2})],
)
def test_different_values_do_not_share_an_entry(cache_path, value, other_value):
    """Check that different values are different keys."""
    cache = ModelCache(hdf_file_path=cache_path)
    cache.cache_outputs({"v": value}, {"y": array([1.0])})
    assert not cache[{"v": other_value}].outputs


@pytest.mark.parametrize(
    "value", [{"a": object()}, array([1, "a"], dtype=object), array([None])]
)
def test_unsupported_value(cache_path, value):
    """Check that the variable that cannot be stored is named."""
    with pytest.raises(TypeError, match="The variable 'v' cannot be stored"):
        ModelCache(hdf_file_path=cache_path).cache_outputs({"v": value}, {})


def test_jacobian(cache_path):
    """Check that the Jacobian is found with a string input."""
    jacobian = {"y": {"x": array([[2.0]])}}
    data = {"x": array([1.0]), "v": array(["é"])}
    ModelCache(hdf_file_path=cache_path).cache_jacobian(data, jacobian)
    entry = ModelCache(hdf_file_path=cache_path)[data]
    assert_array_equal(entry.jacobian["y"]["x"], jacobian["y"]["x"])


def test_file_of_gemseo_cache(cache_path):
    """Check that the entries of a file written by GEMSEO are still found."""
    data = {"x": array([1.0]), "v": array(["2023"])}
    HDF5Cache(hdf_file_path=cache_path).cache_outputs(data, {"y": array(["a"])})
    assert ModelCache(hdf_file_path=cache_path)[data].outputs["y"] == array(["a"])


def test_model_is_not_run_again_for_an_equal_string(tmp_wd):
    """Check that a string from an array of longer strings is found in the cache."""
    model = _SolverModel("Dummy")
    model.execute({"solver": array(["2023"])})
    n_runs = _SolverDiscipline.n_runs
    model.execute({"solver": array(["2023", "2024.1"])[:1]})
    assert _SolverDiscipline.n_runs == n_runs
    assert model.execute({"solver": array(["2024"])})["y"] == array([2024.0])
    assert _SolverDiscipline.n_runs == n_runs + 1


def test_model_in_a_directory_with_an_accent(tmp_wd, monkeypatch):
    """Check that the paths of the metadata can hold any character."""
    directory = tmp_wd / "études"
    directory.mkdir()
    monkeypatch.chdir(directory)
    root = _SolverModel("Dummy").execute()["directory_archive_root"]
    assert "études" in root[0]
    n_runs = _SolverDiscipline.n_runs
    # Another model reads the entry from the file.
    cached_output_data = _SolverModel("Dummy").execute()
    assert _SolverDiscipline.n_runs == n_runs
    assert_array_equal(cached_output_data["directory_archive_root"], root)


def test_cache_viewer(cache_path):
    """Check that the original values are shown."""
    ModelCache(hdf_file_path=cache_path).cache_outputs(
        {"v": array(["é"])}, {"y": array([1.0])}
    )
    assert "é" in cache_viewer(cache_path).to_string()
