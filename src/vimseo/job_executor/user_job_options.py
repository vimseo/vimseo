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

"""The user job options for all job executors."""

from __future__ import annotations

from pydantic import Field

from vimseo.job_executor.base_user_job_options import BaseUserJobSettings


class InteractiveAbaqusUserJobSettings(BaseUserJobSettings):
    """The user options for an Abaqus interactive job."""

    is_implicit: bool = True
    subroutine_names: list[str] = Field(default_factory=lambda: [""])
    abaqus_script: str = ""
    convergence_sources: list[str] = Field(
        default_factory=lambda: ["sta", "msg"],
        description="The extensions of the '<job_name>.<ext>' solver files whose new "
        "lines are surfaced into the log (e.g. 'sta', 'msg', 'dat').",
    )
    convergence_live_tail: bool = Field(
        default=True,
        description="Whether to surface convergence lines during the solve (throttled), "
        "and not only once the solver has exited.",
    )
    convergence_msg_filter: bool = Field(
        default=True,
        description="Whether to keep only the significant lines of the '.msg' file "
        "(warnings, errors, non-convergence, cut-backs, attempts) rather than its "
        "whole content.",
    )


class SlurmAbaqusUserJobSettings(BaseUserJobSettings):
    """The user options for an Abaqus job submitted through Slurm."""

    max_wall_clock_time: int = Field(
        default=1, description="The maximum wall clock time in hours."
    )
    job_type: str = Field(
        default="mono", description="The job type, among 'mono', 'noeud', 'mesca'."
    )


class SlurmUserJobSettings(BaseUserJobSettings):
    """The user options for a job submitted through a generic Slurm cluster.

    They are not tied to a given cluster: what a cluster requires beyond them (an
    account, a QOS, modules to load...) is given by ``sbatch_options`` and
    ``setup_commands``.
    """

    max_wall_clock_time: float = Field(
        default=1.0,
        gt=0.0,
        description="The maximum wall clock time in hours (sbatch option --time).",
    )
    memory: str = Field(
        default="",
        description="The memory reserved for the job, with a unit, e.g. '3G' (sbatch "
        "option --mem). If empty, the default memory of the partition is reserved.",
    )
    partition: str = Field(
        default="",
        description="The Slurm partition. If empty, the default partition is used.",
    )
    sbatch_options: list[str] = Field(
        default_factory=list,
        description="Other sbatch options, written as '#SBATCH' lines of the job "
        "script, e.g. ['--account=p1234', '--qos=short'].",
    )
    setup_commands: list[str] = Field(
        default_factory=list,
        description="The shell commands run by the job script before the command, "
        "e.g. ['module load gcc', 'source /path/to/env.sh'].",
    )
    min_free_disk_space: int = Field(
        default=0,
        ge=0,
        description="The free disk space in GB required in the job directory and in "
        "the temporary directory ($TMPDIR, else /tmp) for the job to run: below it, "
        "the job fails at once with a clear message instead of filling the disk.",
    )
    poll_interval: float = Field(
        default=5.0,
        gt=0.0,
        description="The number of seconds between two checks of the job state.",
    )
    convergence_sources: list[str] = Field(
        default_factory=lambda: ["out"],
        description="The extensions of the '<job_name>.<ext>' files whose new lines "
        "are surfaced into the log; 'out' is the output of the job script.",
    )
    convergence_live_tail: bool = Field(
        default=True,
        description="Whether to surface the new lines while the job runs, and not "
        "only once it is finished.",
    )
