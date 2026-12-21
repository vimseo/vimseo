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
"""Tests of the arguments of the constructor of a model which are its inputs."""

from __future__ import annotations

import inspect
import pickle
from copy import deepcopy
from pathlib import Path

import pytest
from gemseo.algos.parameter_space import ParameterSpace
from gemseo.core.discipline import Discipline
from numpy import array
from numpy.testing import assert_array_equal
from pydantic import ValidationError

from vimseo.analysis_nodes.doe.doe import DOEAnalysisNode
from vimseo.analysis_nodes.doe.doe import DOEInputs
from vimseo.analysis_nodes.doe.doe import DOESettings
from vimseo.api import open_model_results
from vimseo.core.base_discipline_model import BaseDisciplineModel
from vimseo.core.context_inputs import is_same_value
from vimseo.core.context_inputs import to_input_value
from vimseo.core.declarative_model import ModelDeclaration
from vimseo.core.declarative_model import create_model_class
from vimseo.core.model_composition import ModelComposition
from vimseo.core.model_result import ModelResult
from vimseo.problems.mock.mock_pre_run_post.mock_main import MockModel

pytestmark = pytest.mark.fast

LAW = {"name": "power", "exponents": [1.0, 2.0], "options": {"é": True}}


class _Discipline(Discipline):
    """A discipline multiplying its input, and counting its executions."""

    n_runs = 0

    def __init__(self, factor: float = 1.0) -> None:
        super().__init__()
        self.factor = factor
        data = {"x": array([1.0])}
        self.input_grammar.update_from_data(data)
        self.output_grammar.update_from_data({"y": array([1.0])})
        self.default_input_data = data

    def _run(self, input_data):
        type(self).n_runs += 1
        return {"y": self.factor * input_data["x"]}


class _BaseModel(BaseDisciplineModel):
    """A model whose factor is an argument, without promoting it."""

    _DISCIPLINE = _Discipline()
    _EXPECTED_LOAD_CASE = "Dummy"

    def __init__(self, load_case_name="Dummy", factor=1.0, **options) -> None:
        """
        Args:
            factor: The factor.
        """
        super().__init__(load_case_name, **options)
        self._chain.disciplines[0]._discipline.factor = factor


class _Model(_BaseModel):
    """A model with constructor inputs, one of them being passed to its parent."""

    CONSTRUCTOR_INPUT_NAMES = ("factor", "is_linear", "law", "file")

    def __init__(
        self,
        load_case_name="Dummy",
        is_linear=True,
        law=LAW,
        file=Path("mesh.inp"),
        **options,
    ) -> None:
        super().__init__(load_case_name, **options)


def _count_runs(model) -> int:
    """Execute a model and return the number of runs of its discipline."""
    n_runs = _Discipline.n_runs
    model.execute()
    return _Discipline.n_runs - n_runs


def _create_class(value, name: str = "value") -> type:
    """Create a model class with a constructor input of a given default value."""

    class _ValueModel(_BaseModel):
        CONSTRUCTOR_INPUT_NAMES = (name,)

        def __init__(self, load_case_name="Dummy", value=value, **options) -> None:
            super().__init__(load_case_name, **options)

    return _ValueModel


def test_inputs(tmp_wd):
    """Check that the values given to the constructor, or the default ones, are inputs."""
    model = _Model(factor=3.0)
    data = model.default_input_data
    assert model.context_variable_names == ["factor", "is_linear", "law", "file"]
    assert_array_equal(data["factor"], [3.0])
    assert data["is_linear"].dtype == bool
    assert data["is_linear"].tolist() == [True]
    assert data["law"].tolist() == [LAW]
    assert data["file"].tolist() == ["mesh.inp"]
    assert model.geometrical_variable_names == ["x"]
    assert set(model.lower_bounds) <= {"x"}
    assert "law" in str(model.description)
    # The default value of the argument is in the parent class.
    assert_array_equal(_Model().default_input_data["factor"], [1.0])
    # Positional arguments.
    assert_array_equal(_Model("Dummy", False).default_input_data["is_linear"], [False])
    assert model.execute()["y"] == array([3.0])


def test_pre_run_post_model(tmp_wd):
    """Check the arguments of a model made of a pre, a run and a post-processor."""

    class _MockModel(MockModel):
        CONSTRUCTOR_INPUT_NAMES = ("element_type", "hardening_law")

        def __init__(
            self,
            load_case_name,
            element_type="C3D8",
            hardening_law={"name": "power", "exponent": 0.2},  # ruff: ignore[mutable-argument-default]
            **options,
        ) -> None:
            super().__init__(load_case_name, **options)

    output_data = _MockModel("LC1", element_type="C3D20").execute()
    assert output_data["element_type"].tolist() == ["C3D20"]
    assert output_data["hardening_law"][0]["name"] == "power"
    run_id = output_data["run_id"]
    model = _MockModel("LC1", "C3D20")
    assert model.execute()["run_id"] == run_id
    assert _MockModel("LC1").execute()["run_id"] != run_id


def test_unpromoted_arguments(tmp_wd):
    """Check that the models without constructor inputs are unchanged."""
    model = _BaseModel(factor=3.0)
    assert model.get_input_data_names() == ["x"]
    assert "_constructor_arguments" not in model.__dict__


def test_fixed_by_a_subclass(tmp_wd):
    """Check the value of an argument which a subclass sets itself."""

    class _FixedModel(_Model):
        def __init__(self, load_case_name="Dummy", **options) -> None:
            super().__init__(load_case_name, factor=5.0, **options)

    model = _FixedModel()
    assert_array_equal(model.default_input_data["factor"], [5.0])
    assert model.execute()["y"] == array([5.0])


def test_cache(tmp_wd):
    """Check that the cache only returns the results of the same arguments."""
    other_law = {**LAW, "exponents": [1.0, 3.0]}
    models = [{}, {"factor": 2.0}, {"is_linear": False}, {"law": other_law}]
    for arguments in models:
        assert _count_runs(_Model(**arguments)) == 1
    for arguments in models:
        assert _count_runs(_Model(**arguments)) == 0
    # The order of the keys of a dictionary does not matter.
    assert _count_runs(_Model(law=dict(reversed(LAW.items())))) == 0


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("factor", array([2.0])),
        ("is_linear", array([False])),
        ("law", array([{"name": "linear"}])),
        ("law", array(["power"])),
    ],
)
def test_read_only(tmp_wd, name, value):
    """Check that a constructor input can be passed but not changed."""
    model = _Model()
    model.execute({name: model.default_input_data[name]})
    with pytest.raises(RuntimeError, match=rf"The input '{name}' .* is read-only"):
        model.execute({name: value})


def test_mutated_argument(tmp_wd):
    """Check that changing an argument after the creation does not change the input."""
    law = deepcopy(LAW)
    model = _Model(law=law)
    law["exponents"].append(3.0)
    assert model.default_input_data["law"].tolist() == [LAW]
    model.execute()


@pytest.mark.parametrize("copy", [deepcopy, lambda x: pickle.loads(pickle.dumps(x))])
def test_copy(tmp_wd, copy):
    """Check that a copy of a model, e.g. in a parallel DOE, keeps its inputs."""
    model = copy(_Model(factor=3.0, is_linear=False))
    assert model.context_variable_names == ["factor", "is_linear", "law", "file"]
    assert model.execute()["y"] == array([3.0])
    with pytest.raises(RuntimeError, match="is read-only"):
        model.execute({"factor": array([1.0])})


def test_signature():
    """Check that recording the arguments does not hide the signature."""
    names = ["self", "load_case_name", "is_linear", "law", "file", "options"]
    assert list(inspect.signature(_Model.__init__).parameters) == names
    argument_names = inspect.getfullargspec(_Model.__init__)
    assert [*argument_names.args, argument_names.varkw] == names


@pytest.mark.parametrize("archive_manager", ["DirectoryArchive", "MlflowArchive"])
def test_archive(tmp_wd, archive_manager):
    """Check that the simulations are explored by argument, and feed the cache."""
    if archive_manager == "MlflowArchive":
        pytest.importorskip("mlflow")
    options = {
        "archive_manager": archive_manager,
        "directory_archive_root": tmp_wd / "archive",
    }
    _Model(**options).execute()
    model = _Model(factor=2.0, is_linear=False, law={"name": "a"}, **options)
    model.execute()

    # The types are the original ones.
    data = model._archive_manager.get_result()["inputs"]
    assert data["law"].tolist() == [{"name": "a"}]
    assert data["is_linear"].dtype == bool
    assert data["file"].tolist() == ["mesh.inp"]

    results = open_model_results(**options)
    assert len(results) == 2
    for query in (
        "`inputs.is_linear` == False",
        "not `inputs.is_linear`",
        "`inputs.is_linear` == 0",
        "`inputs.factor` > 1",
    ):
        assert len(results.filter(query)) == 1
        assert len(open_model_results(**options, query=query)) == 1
    varying_inputs = results.varying_inputs()
    assert sorted(varying_inputs.index) == ["factor", "is_linear"]
    assert varying_inputs.loc["is_linear", "values"] == [False, True]
    dataset = results.to_dataset()
    assert "factor" in dataset.variable_names
    assert "is_linear" not in dataset.variable_names

    # The archive feeds the cache of the model with the same arguments only.
    for arguments, n_runs in (({}, 0), ({"factor": 7.0}, 1)):
        model = _Model(
            **arguments, **options, cache_file_path=tmp_wd / f"cache_{n_runs}.hdf"
        )
        model.create_cache_from_archive()
        assert _count_runs(model) == n_runs


def test_result(tmp_wd):
    """Check the result of a simulation with a dictionary."""
    model = _Model()
    output_data = model.execute()
    result = ModelResult.from_dict(
        {
            "inputs": {name: output_data[name] for name in model.input_grammar},
            "outputs": {name: output_data[name] for name in model.output_grammar},
        },
        model=model,
    )
    assert result.scalars["law"] == LAW
    assert "law" not in result.scalars()
    assert result.to_dict()["inputs"]["law"] == LAW


def test_missing_values(tmp_wd):
    """Check the runs archived before an argument is a constructor input."""
    options = {
        "archive_manager": "DirectoryArchive",
        "directory_archive_root": tmp_wd / "archive",
    }
    type("_Model", (_BaseModel,), {})(**options).execute()
    cls = type("_Model", (_BaseModel,), {"CONSTRUCTOR_INPUT_NAMES": ("factor",)})
    cls(**options).execute()

    varying_inputs = open_model_results(**options).varying_inputs()
    assert varying_inputs.loc["factor", "values"] == [1.0, "unknown"]


def test_other_model_without_the_input(tmp_wd):
    """Check that an input of a model only does not vary because of another model."""
    options = {
        "archive_manager": "DirectoryArchive",
        "directory_archive_root": tmp_wd / "archive",
    }
    _BaseModel(**options).execute()
    _Model(**options).execute()
    assert open_model_results(**options).varying_inputs().empty


def test_doe(tmp_wd):
    """Check a DOE on a model with constructor inputs."""
    space = ParameterSpace()
    space.add_random_variable("x", "OTUniformDistribution", minimum=1.0, maximum=2.0)
    result = DOEAnalysisNode().execute(
        inputs=DOEInputs(model=_Model(factor=2.0), parameter_space=space),
        settings=DOESettings(n_samples=3, output_names=["y"]),
    )
    dataset = result.dataset
    assert len(dataset) == 3
    assert_array_equal(
        dataset.get_view(variable_names="y").to_numpy(),
        2.0 * dataset.get_view(variable_names="x").to_numpy(),
    )


def test_composition(tmp_wd):
    """Check that a composition depends on the arguments of its base model."""
    composition = ModelComposition("Dummy", base_model=_Model(factor=2.0))
    assert composition.default_input_data["law"].tolist() == [LAW]
    assert composition.execute()["y"] == array([2.0])
    with pytest.raises(RuntimeError, match="is read-only"):
        composition.execute({"factor": array([1.0])})


@pytest.mark.parametrize(
    ("value", "expected_value"),
    [
        (2, array([2])),
        ("a", array(["a"])),
        ([1, 2.5], array([1.0, 2.5])),
        (("a", Path("b")), array(["a", "b"])),
        ([True, False], array([True, False])),
        (array([[1.0, 2.0], [3.0, 4.0]]), array([[1.0, 2.0], [3.0, 4.0]])),
        (array(["ab", "c"], dtype=object), array(["ab", "c"])),
        (
            {"a": (1, array([2.0])), "b": None},
            array([{"a": [1, [2.0]], "b": None}]),
        ),
        ({"a": 1}, array([{"a": 1}])),
        ({}, array([{}])),
        ([], array([])),
    ],
)
@pytest.mark.parametrize("archive_manager", ["DirectoryArchive", "MlflowArchive"])
def test_values(tmp_wd, archive_manager, value, expected_value):
    """Check the conversion of the values, and that the model accepts them."""
    input_value = to_input_value(value)
    assert_array_equal(input_value, expected_value)
    assert input_value.dtype == expected_value.dtype
    assert is_same_value(input_value, value)
    if archive_manager == "MlflowArchive":
        pytest.importorskip("mlflow")
    options = {
        "archive_manager": archive_manager,
        "directory_archive_root": tmp_wd / "archive",
    }
    cls = _create_class(value)
    model = cls(**options)
    assert _count_runs(model) == 1
    assert _count_runs(cls(**options)) == 0
    archived_value = model._archive_manager.get_result()["inputs"]["value"]
    assert is_same_value(input_value, archived_value)


@pytest.mark.parametrize("value", [float("nan"), {"a": float("nan")}])
def test_nan(tmp_wd, value):
    """Check that a model accepts its own value when it is not a number."""
    model = _create_class(value)()
    model.execute()
    model.execute(model.default_input_data)


@pytest.mark.parametrize(
    ("value", "message"),
    [
        (None, "it is of type NoneType"),
        (object(), "it is of type object"),
        ([1, "a"], "its items have different types"),
        ([[1, "a"]], "its items have different types"),
        ([1.0, True], "its items have different types"),
        ([[1.0], [1.0, 2.0]], "its items have different sizes"),
        ({"a": object()}, "it holds an object of type object"),
    ],
)
def test_wrong_value(tmp_wd, value, message):
    """Check the error when an argument cannot be an input."""
    with pytest.raises(
        TypeError,
        match=rf"The constructor input 'value' of the model _ValueModel cannot be an "
        rf"input: {message}\.",
    ):
        _create_class(value)()


def test_unknown_argument(tmp_wd):
    """Check the error when a name is not an argument of the constructor."""
    with pytest.raises(ValueError, match="is not an argument of its constructor"):
        _create_class(1.0, name="typo")()


def test_existing_input(tmp_wd):
    """Check the error when a component has an input named as the argument."""

    class _ExistingInputModel(_BaseModel):
        CONSTRUCTOR_INPUT_NAMES = ("x",)

        def __init__(self, load_case_name="Dummy", x=1.0, **options) -> None:
            super().__init__(load_case_name, **options)

    with pytest.raises(ValueError, match="is already an input of the model"):
        _ExistingInputModel()


@pytest.mark.parametrize("names", ["factor", [1]])
def test_wrong_names(names):
    """Check that the names are a sequence of strings."""
    with pytest.raises(TypeError, match="must be a sequence of strings"):
        type("_WrongModel", (_BaseModel,), {"CONSTRUCTOR_INPUT_NAMES": names})


def test_discipline_options(tmp_wd):
    """Check the arguments of the discipline of a hand-written model."""

    class _OptionsModel(BaseDisciplineModel):
        _EXPECTED_LOAD_CASE = "Dummy"
        _DISCIPLINE_OPTIONS = {"factor": 4.0}  # ruff: ignore[mutable-class-default]
        _DISCIPLINE = _Discipline(**_DISCIPLINE_OPTIONS)
        CONSTRUCTOR_INPUT_NAMES = ("factor",)

    output_data = _OptionsModel().execute()
    assert_array_equal(output_data["factor"], [4.0])
    assert_array_equal(output_data["y"], [4.0])


def test_declared_model(tmp_wd):
    """Check the constructor inputs of a model declared in a YAML file."""
    path = tmp_wd / "model.yaml"
    declaration = (
        "name: Declared\ndiscipline: gemseo.disciplines.analytic:AnalyticDiscipline\n"
        "discipline_options: {expressions: {y: 2*x}}\n"
    )
    path.write_text(f"{declaration}constructor_input_names: [expressions]\n")
    model = create_model_class(ModelDeclaration.from_yaml(path), __name__)("Dummy")
    assert model.context_variable_names == ["expressions"]
    assert model.execute()["expressions"].tolist() == [{"y": "2*x"}]

    path.write_text(f"{declaration}constructor_input_names: [name]\n")
    with pytest.raises(
        (ValueError, ValidationError), match=r"\['name'\] are not in the discipline_op"
    ):
        ModelDeclaration.from_yaml(path)
