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

"""Tests of the solver of a model and of its version."""

from __future__ import annotations

import logging
import pickle

import pytest
from numpy import array

from vimseo.api import open_model_results
from vimseo.config.config_components import Solver
from vimseo.config.configuration_settings import VimseoSettings
from vimseo.config.global_configuration import _configuration as config
from vimseo.core.declarative_model import ModelDeclaration
from vimseo.core.declarative_model import create_model_class
from vimseo.core.model_composition import ModelComposition
from vimseo.job_executor.base_executor import JobExecutor
from vimseo.problems.mock.mock_external_software.mock_external_software import (
    MockExternalSoftware,
)
from vimseo.utilities.test_utils import get_working_mock_command

pytestmark = pytest.mark.fast

COMMAND = "my_solver --version={{solver_version}} job={{job_name}}"


class _Executor(JobExecutor):
    """An executor keeping its command lines instead of running them."""

    command_lines: tuple[str, ...] = ()

    def _execute_external_software(self, cmd, check_subprocess) -> int:
        type(self).command_lines += (self._command_line,)
        return 0


class _Model(MockExternalSoftware):
    """A model whose command is the one of the configuration."""

    SOLVER = "my_solver"

    def __init__(self, load_case_name="LC1", **options) -> None:
        super().__init__(load_case_name, **options)
        solver = config.solvers.get(self.SOLVER, Solver(command_run="unknown"))
        self.run.set_job_executor(_Executor(solver.command_run))


@pytest.fixture(autouse=True)
def solver(monkeypatch) -> Solver:
    """The configuration of the solver."""
    solver = Solver(version="2023", command_run=COMMAND)
    monkeypatch.setitem(config.solvers, "my_solver", solver)
    monkeypatch.setattr(_Executor, "command_lines", ())
    return solver


def test_inputs(tmp_wd):
    """Check that the solver and its version are read-only inputs."""
    model = _Model()
    assert model.context_variable_names == ["solver", "solver_version"]
    assert model.geometrical_variable_names == ["x1"]
    output_data = model.execute()
    assert output_data["solver"].tolist() == ["my_solver"]
    assert output_data["solver_version"].tolist() == ["2023"]
    assert _Executor.command_lines == ("my_solver --version=2023 job=",)
    with pytest.raises(RuntimeError, match=r"'solver_version' .* is read-only"):
        model.execute({"solver_version": array(["2022"])})


def test_no_solver(tmp_wd):
    """Check that a model without solver is unchanged."""
    model = MockExternalSoftware("LC1")
    assert model.get_input_data_names() == ["x1"]


def test_cache(tmp_wd, solver):
    """Check that the cache only returns the results of the configured version."""
    _Model().execute()
    solver.version = "2024"
    _Model().execute()
    versions = ["my_solver --version=2023 job=", "my_solver --version=2024 job="]
    assert list(_Executor.command_lines) == versions
    for version in ("2023", "2024"):
        solver.version = version
        _Model().execute()
    assert list(_Executor.command_lines) == versions


def test_version_changed_after_the_creation(tmp_wd, solver):
    """Check that the command always runs the version which is an input."""
    model = _Model()
    solver.version = "2024"
    assert model.execute()["solver_version"].tolist() == ["2023"]
    assert _Executor.command_lines == ("my_solver --version=2023 job=",)


def test_copy(tmp_wd):
    """Check that a copy of the model, e.g. in a parallel DOE, runs the same version."""
    pickle.loads(pickle.dumps(_Model())).execute()
    assert _Executor.command_lines == ("my_solver --version=2023 job=",)


@pytest.mark.parametrize("archive_manager", ["DirectoryArchive", "MlflowArchive"])
def test_archive(tmp_wd, solver, archive_manager):
    """Check that the simulations are compared by version of the solver."""
    if archive_manager == "MlflowArchive":
        pytest.importorskip("mlflow")
    options = {
        "archive_manager": archive_manager,
        "directory_archive_root": tmp_wd / "archive",
    }
    solver.command_run = "my_solver"
    for version in ("", "2023", "2024"):
        solver.version = version
        _Model(**options).execute()
    results = open_model_results(**options)
    assert len(results.filter("`inputs.solver` == 'my_solver'")) == 3
    assert len(results.filter("`inputs.solver_version` == '2023'")) == 1
    varying_inputs = results.varying_inputs()
    assert list(varying_inputs.index) == ["solver_version"]
    assert varying_inputs.loc["solver_version", "values"] == ["2023", "2024", "unknown"]


def test_no_version(tmp_wd, solver):
    """Check a configuration without version."""
    solver.version = ""
    solver.command_run = "my_solver{% if solver_version %} --version{% endif %}"
    model = _Model()
    assert model.context_variable_names == ["solver"]
    model.execute()
    assert _Executor.command_lines == ("my_solver",)


def test_unknown_version_in_the_command(tmp_wd, solver):
    """Check that a command never runs with an empty version."""
    solver.version = ""
    with pytest.raises(RuntimeError, match="the version is unknown: set the field"):
        _Model().execute()
    assert _Executor.command_lines == ()


def test_solver_not_configured(tmp_wd, caplog, monkeypatch):
    """Check that a model is created without the configuration of its solver.

    E.g. to read results on another computer.
    """
    monkeypatch.delitem(config.solvers, "my_solver")
    with caplog.at_level(logging.WARNING):
        assert _Model().context_variable_names == ["solver"]
    assert "The solver my_solver of the model _Model is not in the" in caplog.text


def test_composition(tmp_wd):
    """Check that a composition gives the version to its base model."""
    composition = ModelComposition("LC1", base_model=_Model())
    assert composition.context_variable_names == ["solver", "solver_version"]
    assert composition.execute()["solver_version"].tolist() == ["2023"]
    assert _Executor.command_lines == ("my_solver --version=2023 job=",)


def test_wrong_type():
    """Check that the name of the solver is a string."""
    with pytest.raises(TypeError, match="SOLVER of _WrongModel must be a string"):
        type("_WrongModel", (_Model,), {"SOLVER": None})


def test_configuration(tmp_wd, monkeypatch):
    """Check that the version is read from the environment variables."""
    monkeypatch.setenv("VIMSEO_SOLVERS__my_solver__VERSION", "2023-FD06")
    monkeypatch.setenv(
        "VIMSEO_SOLVERS__my_solver__COMMAND_RUN", get_working_mock_command()
    )
    assert VimseoSettings().solvers["my_solver"].version == "2023-FD06"


def test_declared_model(tmp_wd):
    """Check the solver of a model declared in a YAML file."""
    path = tmp_wd / "model.yaml"
    path.write_text(
        "name: Declared\ndiscipline: gemseo.disciplines.analytic:AnalyticDiscipline\n"
        "discipline_options: {expressions: {y: 2*x}}\nsolver: my_solver\n"
    )
    model = create_model_class(ModelDeclaration.from_yaml(path), __name__)("Dummy")
    assert model.context_variable_names == ["solver", "solver_version"]
