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

"""A job executor submitting a command to a generic Slurm cluster."""

from __future__ import annotations

import logging
import subprocess
from math import ceil
from pathlib import Path
from time import sleep
from typing import ClassVar

from vimseo.job_executor.job_scheduler.base_job_scheduler_executor import (
    BaseJobSchedulerExecutor,
)
from vimseo.job_executor.user_job_options import SlurmUserJobSettings

LOGGER = logging.getLogger(__name__)

_SCRIPT_TEMPLATE = """\
#!/usr/bin/env bash
# Written by vimseo ({{ executor }}): runs the command below in the job directory
# (sbatch --chdir). Its output goes to {{ output_file }} (sbatch --output) and its exit
# code to {{ exit_code_file }}, read back by vimseo.
#SBATCH --job-name={{ job_name }}
#SBATCH --ntasks=1
#SBATCH --cpus-per-task={{ n_cpus }}
{% if memory %}#SBATCH --mem={{ memory }}
{% endif %}#SBATCH --time={{ time_in_minutes }}
{% if partition %}#SBATCH --partition={{ partition }}
{% endif %}{% for option in sbatch_options %}#SBATCH {{ option }}
{% endfor %}set -euo pipefail

RUN_DIR="$PWD"
finish() {
    echo "$1" > "$RUN_DIR/{{ exit_code_file }}"
    exit "$1"
}
# The time limit and scancel send SIGTERM before killing the job.
trap 'echo "vimseo: the job was terminated (time limit or scancel)." >&2; finish 143' TERM
# A failing setup command stops the job (set -e) with its exit code.
trap 'finish $?' ERR

# Minimal free space (GB): the job directory (results) and the temporary directory
# (working directory of solvers such as code_aster).
MIN_FREE_GB={{ min_free_disk_space }}
for dir in "$RUN_DIR" "${TMPDIR:-/tmp}"; do
    free_gb=$(df -P -BG "$dir" | awk 'NR==2 {gsub("G", "", $4); print $4}')
    if (( free_gb < MIN_FREE_GB )); then
        echo "ERROR disk: $dir has only ${free_gb} GB free (minimum ${MIN_FREE_GB} GB)." >&2
        finish 2
    fi
done

export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-1}"
{% for command in setup_commands %}{{ command }}
{% endfor %}echo "job=${SLURM_JOB_ID:-} host=$(hostname) cpus=$(grep Cpus_allowed_list /proc/self/status | cut -f2)"
echo "run_dir=$RUN_DIR"
start=$(date +%s)
rc=0
{{ command }} || rc=$?
echo "command rc=$rc in $(( $(date +%s) - start )) s"
# Memory peak of the job (not kept by sacct without slurmdbd): compare it to --mem.
echo "MaxRSS=$(sstat -n -P -j "${SLURM_JOB_ID:-0}.batch" --format=MaxRSS 2>/dev/null || true) (--mem=${SLURM_MEM_PER_NODE:-?}M)"
finish "$rc"
"""


class SlurmExecutor(BaseJobSchedulerExecutor):
    """A job executor submitting a command to a generic Slurm cluster.

    The command is run by a job script written in the job directory,
    ``<job_name>.sbatch``, submitted with ``sbatch``. The executor then waits for the
    end of the job, surfacing the new lines of its output ``<job_name>.out`` into the
    log, and returns the exit code of the command, written by the job script in
    ``<job_name>.exit_code``.

    Nothing in it is specific to a cluster: the resources are requested with the
    user job options (:class:`.SlurmUserJobSettings`), and what a cluster requires
    beyond them (an account, modules to load...) is given by the options
    ``sbatch_options`` and ``setup_commands``. The job directory must be visible from
    the compute nodes (a shared file system), and the command runs in the
    environment of the submission, propagated by ``sbatch``.

    If the waiting process is interrupted (e.g. Ctrl+C), the job is cancelled.
    """

    _USER_JOB_OPTIONS_MODEL = SlurmUserJobSettings

    _DEFAULT_JOB_NAME: ClassVar[str] = "slurm_job"
    """The job name when the user job option ``job_name`` is empty."""

    _SBATCH: ClassVar[str] = "sbatch"
    """The command submitting a job."""

    _SQUEUE: ClassVar[str] = "squeue"
    """The command giving the state of a job."""

    _SCANCEL: ClassVar[str] = "scancel"
    """The command cancelling a job."""

    _SCONTROL: ClassVar[str] = "scontrol"
    """The command giving the final state of a job."""

    _ACTIVE_STATES: ClassVar[frozenset[str]] = frozenset({
        "PENDING",
        "CONFIGURING",
        "RUNNING",
        "COMPLETING",
        "SUSPENDED",
        "RESIZING",
        "REQUEUED",
        "REQUEUE_FED",
        "REQUEUE_HOLD",
        "SIGNALING",
        "STAGE_OUT",
    })
    """The states of a job that is not finished."""

    _EXIT_CODE_FILE_TIMEOUT: ClassVar[float] = 30.0
    """The number of seconds to wait for the exit code file once the job is finished,
    since a shared file system may show it late."""

    _job_id: int
    """The Slurm identifier of the job, ``-1`` before its submission."""

    def __init__(self, command_template: str = ""):
        super().__init__(command_template)

    @property
    def job_id(self) -> int:
        """The Slurm identifier of the last submitted job, ``-1`` if none."""
        return self._job_id

    @property
    def script_path(self) -> Path:
        """The path to the job script."""
        return Path(self._job_directory) / f"{self._job_name}.sbatch"

    @property
    def output_path(self) -> Path:
        """The path to the output of the job script."""
        return Path(self._job_directory) / f"{self._job_name}.out"

    @property
    def exit_code_path(self) -> Path:
        """The path to the file holding the exit code of the command."""
        return Path(self._job_directory) / f"{self._job_name}.exit_code"

    def _set_job_options(self, job_directory: Path) -> None:
        super()._set_job_options(Path(job_directory).resolve())
        self._job_name = self._job_name or self._DEFAULT_JOB_NAME
        self._job_options["job_name"] = self._job_name
        self._set_job_scheduler_job_directory()
        self._job_id = -1

    def _set_job_scheduler_job_directory(self) -> None:
        """The job runs in the job directory itself, on a shared file system."""
        self._job_scheduler_job_directory = Path(self._job_directory)

    def execute(self, check_subprocess: bool = False) -> int:
        self._command_line = self._replace_in_command_line(self._command_template)
        self._write_cmd_card(self._job_directory)
        self.exit_code_path.unlink(missing_ok=True)
        self.output_path.unlink(missing_ok=True)

        error = self._submit()
        if error == 0:
            try:
                self._wait_for_job()
            except BaseException:
                self._terminate_external_software()
                raise
            error = self._read_exit_code()

        if check_subprocess and error != 0:
            raise subprocess.CalledProcessError(
                returncode=error, cmd=self._command_line
            )
        return error

    def _write_cmd_card(self, job_directory: Path, **options) -> None:
        options = self._job_options
        content = self._render_template(
            _SCRIPT_TEMPLATE,
            {
                **options,
                "executor": self.__class__.__name__,
                "command": self._command_line,
                "time_in_minutes": ceil(options["max_wall_clock_time"] * 60),
                "output_file": self.output_path.name,
                "exit_code_file": self.exit_code_path.name,
            },
        )
        self.script_path.write_text(f"{content}\n")

    def _submit(self) -> int:
        """Submit the job script.

        Returns:
            The exit code of ``sbatch``.
        """
        command = [
            self._SBATCH,
            "--parsable",
            f"--chdir={self._job_directory}",
            f"--output={self.output_path}",
            self.script_path.name,
        ]
        LOGGER.info("Submitting the command %s to Slurm.", self._command_line)
        process = subprocess.run(
            command,
            cwd=self._job_directory,
            capture_output=True,
            text=True,
            check=False,
        )
        if process.returncode != 0:
            LOGGER.error(
                "The submission of %s failed: %s",
                self.script_path,
                process.stderr.strip(),
            )
            return process.returncode

        # The output is "<job_id>" or "<job_id>;<cluster>".
        self._job_id = int(process.stdout.strip().split(";")[0])
        LOGGER.info(
            "Slurm job %s submitted, its output is %s.", self._job_id, self.output_path
        )
        return 0

    def _get_state(self) -> str:
        """Return the state of the job.

        Returns:
            The state given by ``squeue``, or an empty string when the job is no
            longer known to the queue, i.e. finished.
        """
        process = subprocess.run(
            [self._SQUEUE, "--noheader", f"--jobs={self._job_id}", "--format=%T"],
            capture_output=True,
            text=True,
            check=False,
        )
        if process.returncode != 0:
            if "Invalid job id" in process.stderr:
                return ""
            # E.g. the controller does not answer for a while: retry later.
            LOGGER.warning(
                "squeue failed for job %s: %s", self._job_id, process.stderr.strip()
            )
            return "UNKNOWN"
        return process.stdout.strip()

    def _wait_for_job(self) -> None:
        """Wait for the end of the job.

        Its new output lines are surfaced into the log while it runs when the option
        ``convergence_live_tail`` is on, and once it is finished in any case.
        """
        live_tail = self._job_options["convergence_live_tail"]
        poll_interval = self._job_options["poll_interval"]
        previous_state = ""
        while True:
            state = self._get_state()
            if state != "UNKNOWN" and state not in self._ACTIVE_STATES:
                break
            if state != previous_state:
                LOGGER.info("Slurm job %s is %s.", self._job_id, state)
                previous_state = state
            if live_tail:
                self._fetch_convergence_safely()
            sleep(poll_interval)
        self._fetch_convergence_safely()

    def _read_exit_code(self) -> int:
        """Return the exit code of the command, written by the job script.

        Returns:
            The exit code, or 1 when the job ended without writing it, e.g. when it
            was killed for exceeding its memory.
        """
        waited = 0.0
        while not self.exit_code_path.is_file():
            if waited >= self._EXIT_CODE_FILE_TIMEOUT:
                LOGGER.error(
                    "Slurm job %s ended without writing its exit code (%s); "
                    "see its output %s.",
                    self._job_id,
                    self._get_final_state(),
                    self.output_path,
                )
                return 1
            sleep(1.0)
            waited += 1.0
        exit_code = int(self.exit_code_path.read_text().strip())
        if exit_code != 0:
            LOGGER.error(
                "Slurm job %s exited with code %s; see its output %s.",
                self._job_id,
                exit_code,
                self.output_path,
            )
        return exit_code

    def _get_final_state(self) -> str:
        """Return the final state of the job, as far as Slurm still knows it.

        Returns:
            The state and the reason given by ``scontrol``, or a placeholder.
        """
        process = subprocess.run(
            [self._SCONTROL, "--oneliner", "show", "job", str(self._job_id)],
            capture_output=True,
            text=True,
            check=False,
        )
        fields = dict(
            item.split("=", 1) for item in process.stdout.split() if "=" in item
        )
        if "JobState" not in fields:
            return "final state unknown"
        return f"state {fields['JobState']}, reason {fields.get('Reason', 'None')}"

    def _terminate_external_software(self) -> None:
        """Cancel the job if it was submitted."""
        if self._job_id > 0:
            LOGGER.warning("Cancelling Slurm job %s.", self._job_id)
            subprocess.run(
                [self._SCANCEL, str(self._job_id)],
                capture_output=True,
                check=False,
            )
