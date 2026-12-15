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

"""The execution of the chain of components of a model in another process.

A model given a chain executor (:meth:`.IntegratedModel.set_chain_executor`) does not
execute its chain of components itself: it writes a *chain job* in its scratch job
directory, i.e. the pickled chain and its input data, and has the executor run the
command line interface of this module on it, e.g. in a Slurm job::

    vimseo_execute_chain <job_directory>

This command executes the chain and writes its output data, or the traceback of the
error, in the job directory, where the model reads them back to archive the result.
The chain is unpickled in the other process, which must therefore run the same Python
environment, and see the job directory (a shared file system for a cluster).
"""

from __future__ import annotations

import logging
import pickle
import shlex
import sys
import traceback
from pathlib import Path
from typing import TYPE_CHECKING
from typing import Any

if TYPE_CHECKING:
    from collections.abc import Mapping

    from gemseo.core.chains.chain import MDOChain

LOGGER = logging.getLogger(__name__)

CHAIN_FILE_NAME = "chain.pkl"
"""The name of the file of the pickled chain of components."""

INPUT_DATA_FILE_NAME = "chain_input_data.pkl"
"""The name of the file of the pickled input data of the chain."""

OUTPUT_DATA_FILE_NAME = "chain_output_data.pkl"
"""The name of the file of the pickled output data of the chain."""

ERROR_FILE_NAME = "chain_error.txt"
"""The name of the file of the traceback of an error raised by the chain."""


class ChainExecutionError(RuntimeError):
    """An error preventing the execution of the chain of a model in a job."""


def get_chain_command(job_directory: str | Path = ".") -> str:
    """Return the command line executing a chain job.

    It runs the command line interface with the Python interpreter of the current
    process, so that the chain is unpickled in the same environment. The interface is
    called with ``-c`` rather than ``-m``: ``vimseo`` imports all its modules when it
    is imported, the module of the interface included, which ``-m`` warns about.

    Args:
        job_directory: The job directory. By default, the current directory, i.e.
            the job directory when the command runs in it.

    Returns:
        The command line.
    """
    return shlex.join([
        sys.executable,
        "-c",
        "from vimseo.core.chain_execution_entry_point import main; main()",
        str(job_directory),
    ])


def write_chain_job(
    job_directory: str | Path, chain: MDOChain, input_data: Mapping[str, Any]
) -> None:
    """Write a chain job, i.e. the chain and its input data.

    The files of a previous execution in this directory are removed.

    Args:
        job_directory: The job directory.
        chain: The chain of components.
        input_data: The input data of the chain.
    """
    job_directory = Path(job_directory)
    for name in (OUTPUT_DATA_FILE_NAME, ERROR_FILE_NAME):
        (job_directory / name).unlink(missing_ok=True)
    with (job_directory / CHAIN_FILE_NAME).open("wb") as file:
        pickle.dump(chain, file)
    with (job_directory / INPUT_DATA_FILE_NAME).open("wb") as file:
        pickle.dump(dict(input_data), file)


def execute_chain_job(job_directory: str | Path) -> int:
    """Execute a chain job and write its output data.

    If the chain raises an error, its traceback is written instead.

    Args:
        job_directory: The job directory.

    Returns:
        0 if the chain was executed, 1 otherwise.
    """
    job_directory = Path(job_directory).resolve()
    try:
        with (job_directory / CHAIN_FILE_NAME).open("rb") as file:
            chain = pickle.load(file)
        with (job_directory / INPUT_DATA_FILE_NAME).open("rb") as file:
            input_data = pickle.load(file)
        LOGGER.info(
            "Executing the chain of components %s in %s.",
            ", ".join(discipline.name for discipline in chain.disciplines),
            job_directory,
        )
        chain.execute(input_data)
        output_data = dict(chain.get_output_data())
    except Exception:  # ruff: ignore[blind-except]
        message = traceback.format_exc()
        LOGGER.error("The execution of the chain failed:\n%s", message)  # ruff: ignore[error-instead-of-exception]
        (job_directory / ERROR_FILE_NAME).write_text(message)
        return 1

    with (job_directory / OUTPUT_DATA_FILE_NAME).open("wb") as file:
        pickle.dump(output_data, file)
    LOGGER.info("The output data of the chain are written in %s.", job_directory)
    return 0


def read_chain_output_data(job_directory: str | Path) -> dict[str, Any]:
    """Read the output data of an executed chain job.

    Args:
        job_directory: The job directory.

    Returns:
        The output data of the chain.

    Raises:
        ChainExecutionError: When the chain raised an error, or when the job wrote
            no output data, e.g. when it was killed.
    """
    job_directory = Path(job_directory)
    error_path = job_directory / ERROR_FILE_NAME
    if error_path.is_file():
        msg = (
            f"The chain of components raised an error in the job {job_directory}:\n"
            f"{error_path.read_text()}"
        )
        raise ChainExecutionError(msg)

    output_path = job_directory / OUTPUT_DATA_FILE_NAME
    if not output_path.is_file():
        msg = (
            f"The job {job_directory} wrote no output data: the chain of components "
            f"was not executed to its end (e.g. the job was killed, or could not "
            f"start). See the output of the job in this directory."
        )
        raise ChainExecutionError(msg)

    with output_path.open("rb") as file:
        return pickle.load(file)
