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

"""The command line interface executing the chain job of a model.

See :mod:`vimseo.core.chain_execution`.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from vimseo.core.chain_execution import execute_chain_job

if TYPE_CHECKING:
    from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> None:
    """Execute a chain job from the command line.

    Args:
        argv: The command line arguments. If ``None``, those of the process.
    """
    parser = argparse.ArgumentParser(
        prog="vimseo_execute_chain",
        description="Execute the chain of components of a model, written in a job "
        "directory by a model given a chain executor, and write its output data "
        "in this directory.",
    )
    parser.add_argument(
        "job_directory",
        type=Path,
        help="The job directory, holding the pickled chain and its input data.",
    )
    arguments = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)8s - %(asctime)s: %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stdout,
        force=True,
    )
    sys.exit(execute_chain_job(arguments.job_directory))


if __name__ == "__main__":
    main()
