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

"""The execution of the chain of a model in another process."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from gemseo.core.chains.chain import MDOChain
from gemseo.core.discipline.discipline import Discipline
from numpy import array
from numpy.testing import assert_array_equal

from vimseo.api import create_model
from vimseo.core.chain_execution import CHAIN_FILE_NAME
from vimseo.core.chain_execution import ERROR_FILE_NAME
from vimseo.core.chain_execution import OUTPUT_DATA_FILE_NAME
from vimseo.core.chain_execution import ChainExecutionError
from vimseo.core.chain_execution import execute_chain_job
from vimseo.core.chain_execution import get_chain_command
from vimseo.core.chain_execution import read_chain_output_data
from vimseo.core.chain_execution import write_chain_job
from vimseo.core.chain_execution_entry_point import main
from vimseo.core.model_metadata import MetaDataNames
from vimseo.job_executor.base_interactive_executor import BaseInteractiveExecutor
from vimseo.storage_management.base_storage_manager import PersistencyPolicy

pytestmark = pytest.mark.fast


class _Failing(Discipline):
    """A discipline raising an error."""

    def __init__(self):
        super().__init__()
        self.input_grammar.update_from_names(["x"])
        self.output_grammar.update_from_names(["y"])

    def _run(self, input_data):
        msg = "a failure of the chain"
        raise ValueError(msg)


def _chain_executor() -> BaseInteractiveExecutor:
    """An executor running the chain in a subprocess of the current machine."""
    return BaseInteractiveExecutor(get_chain_command())


def test_get_chain_command():
    """The command runs the module with the interpreter of the current process."""
    assert get_chain_command("/a/job") == (
        f"{sys.executable} -c 'from vimseo.core.chain_execution_entry_point import "
        f"main; main()' /a/job"
    )


def test_execute_chain_job(tmp_wd):
    """A chain job written in a directory is executed, and its outputs read back."""
    model = create_model("BendingTestAnalytical", "Cantilever")
    write_chain_job(tmp_wd, model._chain, model.default_input_data)

    assert execute_chain_job(tmp_wd) == 0

    output_data = read_chain_output_data(tmp_wd)
    model._chain.execute(model.default_input_data)
    expected = model._chain.get_output_data()
    assert output_data.keys() == expected.keys()
    for name, value in expected.items():
        assert_array_equal(output_data[name], value)


def test_execute_chain_job_error(tmp_wd):
    """The traceback of an error of the chain is raised when reading the outputs."""
    write_chain_job(tmp_wd, MDOChain([_Failing()]), {"x": array([1.0])})

    assert execute_chain_job(tmp_wd) == 1

    assert not (tmp_wd / OUTPUT_DATA_FILE_NAME).exists()
    with pytest.raises(ChainExecutionError, match="a failure of the chain"):
        read_chain_output_data(tmp_wd)


def test_read_chain_output_data_without_outputs(tmp_wd):
    """A job that wrote no outputs, e.g. a killed one, raises an error."""
    with pytest.raises(ChainExecutionError, match="wrote no output data"):
        read_chain_output_data(tmp_wd)


def test_write_chain_job_removes_previous_results(tmp_wd):
    """The outputs and the error of a previous execution are removed."""
    (tmp_wd / OUTPUT_DATA_FILE_NAME).write_text("")
    (tmp_wd / ERROR_FILE_NAME).write_text("")

    write_chain_job(tmp_wd, MDOChain([_Failing()]), {"x": array([1.0])})

    assert (tmp_wd / CHAIN_FILE_NAME).is_file()
    assert not (tmp_wd / OUTPUT_DATA_FILE_NAME).exists()
    assert not (tmp_wd / ERROR_FILE_NAME).exists()


@pytest.mark.parametrize(("chain", "exit_code"), [(False, 0), (True, 1)])
def test_main(tmp_wd, chain, exit_code):
    """The command line interface exits with the exit code of the execution."""
    if chain:
        write_chain_job(tmp_wd, MDOChain([_Failing()]), {"x": array([1.0])})
    else:
        model = create_model("BendingTestAnalytical", "Cantilever")
        write_chain_job(tmp_wd, model._chain, model.default_input_data)

    with pytest.raises(SystemExit) as error:
        main([str(tmp_wd)])

    assert error.value.code == exit_code


def test_command_line(tmp_wd):
    """The command executes a chain job in a new Python process."""
    model = create_model("BendingTestAnalytical", "Cantilever")
    write_chain_job(tmp_wd, model._chain, model.default_input_data)

    process = subprocess.run(
        get_chain_command(tmp_wd), shell=True, capture_output=True, text=True
    )

    assert process.returncode == 0, process.stdout + process.stderr
    assert "The output data of the chain are written" in process.stdout
    assert "reaction_forces" in read_chain_output_data(tmp_wd)


@pytest.mark.parametrize(
    ("model_name", "load_case_name"),
    [("BendingTestAnalytical", "Cantilever"), ("MockExternalSoftware", "LC1")],
)
def test_model_with_chain_executor(tmp_wd, model_name, load_case_name):
    """A model executing its chain in another process gets the same outputs, and
    archives its result as usual."""
    reference = create_model(
        model_name,
        load_case_name,
        directory_archive_root="reference_archive",
        directory_scratch_root="reference_scratch",
    )
    reference.cache = None
    expected = reference.execute()

    model = create_model(
        model_name,
        load_case_name,
        directory_scratch_persistency=PersistencyPolicy.DELETE_NEVER,
    )
    model.cache = None
    assert model.chain_executor is None
    executor = _chain_executor()
    model.set_chain_executor(executor)
    assert model.chain_executor is executor
    output_data = model.execute()

    assert output_data[MetaDataNames.error_code][0] == 0
    for name in reference._chain.output_grammar.names:
        assert_array_equal(output_data[name], expected[name])
    # The chain job is in the scratch job directory, which the model resolves.
    job_directory = Path(model.scratch_job_directory).resolve()
    assert (job_directory / OUTPUT_DATA_FILE_NAME).is_file()
    assert Path(output_data[MetaDataNames.directory_archive_job][0]).is_dir()

    model.set_chain_executor(None)
    assert model.chain_executor is None


def test_model_with_chain_executor_error(tmp_wd):
    """A model whose chain job writes no outputs raises an error, and aborts the
    archive of the run."""
    model = create_model("MockExternalSoftware", "LC1")
    model.cache = None
    # A command doing nothing, so that no outputs are written.
    model.set_chain_executor(BaseInteractiveExecutor("true"))

    with pytest.raises(ChainExecutionError, match="wrote no output data"):
        model.execute()
