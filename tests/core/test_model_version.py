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

import pytest
from gemseo.core.discipline import Discipline
from numpy import array
from pandas import DataFrame
from pydantic import ValidationError

from vimseo.analysis_nodes.doe.custom_doe import CustomDOEAnalysisNode
from vimseo.api import open_model_results
from vimseo.core.base_discipline_model import BaseDisciplineModel
from vimseo.core.declarative_model import ModelDeclaration
from vimseo.core.declarative_model import create_model_class
from vimseo.core.model_composition import ModelComposition

pytestmark = pytest.mark.fast


class _Discipline(Discipline):
    """A discipline counting its executions."""

    n_runs = 0

    def __init__(self) -> None:
        super().__init__()
        data = {"x": array([1.0])}
        self.input_grammar.update_from_data(data)
        self.output_grammar.update_from_data({"y": array([1.0])})
        self.default_input_data = data

    def _run(self, input_data):
        type(self).n_runs += 1
        return {"y": 2.0 * input_data["x"]}


class _Model(BaseDisciplineModel):
    """A model without version."""

    _DISCIPLINE = _Discipline()
    _EXPECTED_LOAD_CASE = "Dummy"


def _create_model(version: str = "", **options) -> BaseDisciplineModel:
    """Create the model with a version, as if its code had been changed."""
    return type("_Model", (_Model,), {"VERSION": version})("Dummy", **options)


def _count_runs(model, **input_data) -> int:
    """Execute a model and return the number of runs of its discipline."""
    n_runs = _Discipline.n_runs
    assert model.execute(input_data)["y"] == array([2.0])
    return _Discipline.n_runs - n_runs


def test_version_is_an_input(tmp_wd):
    """Check that the version is an input which is not a parameter of the model."""
    model = _create_model("1.0")
    assert model.get_input_data_names() == ["x", "model_version"]
    assert model.default_input_data["model_version"] == array(["1.0"])
    assert model.context_variable_names == ["model_version"]
    assert model.geometrical_variable_names == ["x"]
    assert "model_version" not in model.lower_bounds
    assert str(model.description).startswith("Model _Model (version 1.0): ")


def test_no_version(tmp_wd):
    """Check that a model without version has no additional input."""
    model = _create_model()
    assert model.get_input_data_names() == ["x"]
    assert model.context_variable_names == []
    assert "(version" not in str(model.description)


def test_cache(tmp_wd):
    """Check that the cache only returns the results of the current version."""
    assert _count_runs(_create_model()) == 1
    assert _count_runs(_create_model("1.0")) == 1
    assert _count_runs(_create_model("1.1")) == 1
    # The entries of the other versions are kept.
    for version in ("", "1.0", "1.1"):
        assert _count_runs(_create_model(version)) == 0


def test_read_only(tmp_wd):
    """Check that the version can be passed but not changed."""
    model = _create_model("1.1")
    assert _count_runs(model, model_version=array(["1.1"])) == 1
    with pytest.raises(
        RuntimeError,
        match=r"The input 'model_version' of the model _Model is read-only: its value "
        r"is \['1\.1'\]",
    ):
        model.execute({"model_version": array(["1.0"])})

    model.default_input_data["model_version"] = array(["1.0"])
    with pytest.raises(RuntimeError, match="is read-only"):
        model.execute()


def test_read_only_with_a_namespace(tmp_wd):
    """Check the version in a process renaming the inputs, e.g. a calibration."""
    model = _create_model("1.1")
    for name in model.get_input_data_names():
        model.add_namespace_to_input(name, "ns")
    assert model.execute({"ns:x": array([1.0])})["y"] == array([2.0])
    with pytest.raises(
        RuntimeError, match=r"The input 'ns:model_version' .* read-only"
    ):
        model.execute({"ns:model_version": array(["1.0"])})


@pytest.mark.parametrize("archive_manager", ["DirectoryArchive", "MlflowArchive"])
def test_archive(tmp_wd, archive_manager):
    """Check that the simulations are explored by version, and feed the cache."""
    if archive_manager == "MlflowArchive":
        pytest.importorskip("mlflow")
    options = {
        "archive_manager": archive_manager,
        "directory_archive_root": tmp_wd / "archive",
    }
    for version in ("", "1.0", "1.1"):
        _create_model(version, **options).execute()

    results = open_model_results(**options)
    assert len(results) == 3
    assert len(results.filter("`inputs.model_version` == '1.0'")) == 1
    varying_inputs = results.varying_inputs()
    assert list(varying_inputs.index) == ["model_version"]
    assert varying_inputs.loc["model_version", "values"] == ["1.0", "1.1", "unknown"]
    assert results.duplicates().empty
    # A missing version is not the same as a known one.
    results = results.filter("not `inputs.model_version` == '1.1'")
    assert list(results.varying_inputs().index) == ["model_version"]

    model = _create_model("1.1", **options)
    model.create_cache_from_archive()
    assert _count_runs(model) == 0
    model = _create_model("1.2", **options)
    model.create_cache_from_archive()
    assert _count_runs(model) == 1


def test_doe_over_versions(tmp_wd):
    """Check that a DOE does not silently skip the samples of another version."""
    samples = DataFrame({"x": [1.0, 1.0], "model_version": ["1.0", "1.1"]})
    with pytest.raises((RuntimeError, ValueError)):
        CustomDOEAnalysisNode().execute(
            model=_create_model("1.1"), input_dataset=samples, output_names=["y"]
        )


def test_composition(tmp_wd):
    """Check that a composition depends on the version of its base model."""
    composition = ModelComposition("Dummy", base_model=_create_model("1.0"))
    assert composition.context_variable_names == ["model_version"]
    assert composition.geometrical_variable_names == ["x"]
    assert composition.execute()["model_version"] == array(["1.0"])
    with pytest.raises(RuntimeError, match="is read-only"):
        composition.execute({"model_version": array(["1.1"])})


def test_existing_input(tmp_wd):
    """Check the error when a component already has an input named as the version."""

    class _VersionedComposition(ModelComposition):
        VERSION = "2.0"

    with pytest.raises(ValueError, match="already have an input named 'model_version'"):
        _VersionedComposition("Dummy", base_model=_create_model("1.0"))


def test_wrong_type():
    """Check that the version is a string."""
    with pytest.raises(
        TypeError, match=r"VERSION of _Model must be a string, not 1\.0"
    ):
        type("_Model", (_Model,), {"VERSION": 1.0})


def test_declared_model(tmp_wd):
    """Check the version of a model declared in a YAML file."""
    path = tmp_wd / "model.yaml"
    declaration = (
        "name: Declared\ndiscipline: gemseo.disciplines.analytic:AnalyticDiscipline\n"
    )
    declaration += "discipline_options: {expressions: {y: 2*x}}\n"
    path.write_text(f'{declaration}version: "1.10"\n')
    cls = create_model_class(ModelDeclaration.from_yaml(path), __name__)
    assert cls("Dummy").default_input_data["model_version"] == array(["1.10"])

    # Without quotes, the version would be 1.1.
    path.write_text(f"{declaration}version: 1.10\n")
    with pytest.raises((ValueError, ValidationError), match="version"):
        ModelDeclaration.from_yaml(path)
