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

"""A job executor submitting the chain of components of a model to Slurm."""

from __future__ import annotations

from typing import ClassVar

from vimseo.core.chain_execution import get_chain_command
from vimseo.job_executor.job_scheduler.slurm_executor import SlurmExecutor


class SlurmChainExecutor(SlurmExecutor):
    """A job executor submitting the chain of components of a model to Slurm.

    Given to a model by :meth:`.IntegratedModel.set_chain_executor`, it runs the whole
    chain of the model (e.g. its pre-processor, the external software and its
    post-processor) in a Slurm job, through the command ``vimseo_execute_chain``
    (see :mod:`vimseo.core.chain_execution`), with the Python interpreter of the
    current process.

    Examples:
        >>> from vimseo.api import create_model
        >>> from vimseo.job_executor.user_job_options import SlurmUserJobSettings
        >>> model = create_model("MyModel", "MyLoadCase")
        >>> executor = SlurmChainExecutor()
        >>> executor.set_options(SlurmUserJobSettings(n_cpus=2, memory="3G"))
        >>> model.set_chain_executor(executor)
        >>> model.execute()
    """

    _DEFAULT_JOB_NAME: ClassVar[str] = "vimseo_chain"

    def __init__(self, command_template: str = ""):
        """
        Args:
            command_template: The command executing the chain job in the job
                directory. If empty, ``vimseo_execute_chain`` run with the Python
                interpreter of the current process.
        """
        super().__init__(command_template or get_chain_command())
