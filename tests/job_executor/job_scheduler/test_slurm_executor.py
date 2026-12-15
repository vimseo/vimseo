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

"""The generic Slurm executor, with fake Slurm commands and with a real Slurm."""

from __future__ import annotations

import logging
import shutil
import subprocess
from typing import TYPE_CHECKING

import pytest
from numpy.testing import assert_array_equal

from vimseo.api import create_model
from vimseo.core.chain_execution import get_chain_command
from vimseo.core.model_metadata import MetaDataNames
from vimseo.job_executor.job_scheduler.slurm_chain_executor import SlurmChainExecutor
from vimseo.job_executor.job_scheduler.slurm_executor import SlurmExecutor
from vimseo.job_executor.user_job_options import SlurmUserJobSettings

if TYPE_CHECKING:
    from pathlib import Path

_LOGGER_NAMES = ("vimseo.job_executor.job_scheduler", "vimseo.job_executor")

# A fake sbatch: runs the job script at once, as job 42, unless FAKE_SBATCH_NO_RUN is
# set (a job killed before writing its exit code), or rejects it if FAKE_SBATCH_REJECT
# is set.
_FAKE_SBATCH = """#!/usr/bin/env bash
if [[ -n "${FAKE_SBATCH_REJECT:-}" ]]; then
    echo "sbatch: error: Memory specification can not be satisfied" >&2
    exit 1
fi
for argument in "$@"; do
    case "$argument" in
        --chdir=*) chdir="${argument#--chdir=}" ;;
        --output=*) output="${argument#--output=}" ;;
        --*) ;;
        *) script="$argument" ;;
    esac
done
cd "$chdir"
if [[ -z "${FAKE_SBATCH_NO_RUN:-}" ]]; then
    SLURM_JOB_ID=42 SLURM_CPUS_PER_TASK=2 bash "$script" > "$output" 2>&1
fi
echo 42
"""

_FAKE_COMMANDS = {
    "sbatch": _FAKE_SBATCH,
    "squeue": '#!/usr/bin/env bash\necho "slurm_load_jobs error: Invalid job id '
    'specified" >&2\nexit 1\n',
    "scontrol": "#!/usr/bin/env bash\necho JobId=42 JobState=OUT_OF_MEMORY Reason=None\n",
    "scancel": '#!/usr/bin/env bash\necho "$@" > "$FAKE_SLURM_DIR/scancel_calls"\n',
}


@pytest.fixture
def fake_slurm(tmp_path, monkeypatch) -> Path:
    """Fake Slurm commands used by the executor; returns their directory."""
    directory = tmp_path / "fake_slurm"
    directory.mkdir()
    for name, content in _FAKE_COMMANDS.items():
        path = directory / name
        path.write_text(content)
        path.chmod(0o755)
        monkeypatch.setattr(SlurmExecutor, f"_{name.upper()}", str(path))
    monkeypatch.setenv("FAKE_SLURM_DIR", str(directory))
    monkeypatch.setattr(SlurmExecutor, "_EXIT_CODE_FILE_TIMEOUT", 0.0)
    return directory


@pytest.fixture
def job_directory(tmp_path) -> Path:
    directory = tmp_path / "job"
    directory.mkdir()
    return directory


def _create_executor(command: str, job_directory: Path, **options) -> SlurmExecutor:
    executor = SlurmExecutor(command)
    executor.set_options(SlurmUserJobSettings(poll_interval=0.01, **options))
    executor._set_job_options(job_directory)
    return executor


@pytest.mark.fast
def test_script(job_directory):
    """The job script requests the resources of the user job options."""
    executor = _create_executor(
        "run {{ n_cpus }}",
        job_directory,
        n_cpus=4,
        job_name="my_job",
        max_wall_clock_time=0.5,
        memory="3G",
        partition="big",
        sbatch_options=["--account=p1234", "--qos=short"],
        setup_commands=["module load gcc"],
        min_free_disk_space=5,
    )
    executor._command_line = executor._replace_in_command_line("run {{ n_cpus }}")
    executor._write_cmd_card(job_directory)

    script = (job_directory / "my_job.sbatch").read_text()
    for line in (
        "#SBATCH --job-name=my_job",
        "#SBATCH --cpus-per-task=4",
        "#SBATCH --time=30",
        "#SBATCH --mem=3G",
        "#SBATCH --partition=big",
        "#SBATCH --account=p1234",
        "#SBATCH --qos=short",
        "MIN_FREE_GB=5",
        "module load gcc",
        "run 4 || rc=$?",
    ):
        assert line in script.splitlines()
    assert executor.script_path == job_directory / "my_job.sbatch"
    assert executor.output_path == job_directory / "my_job.out"


@pytest.mark.fast
def test_script_defaults(job_directory):
    """Without memory and partition, those of the cluster are used."""
    executor = _create_executor("run", job_directory)
    executor._command_line = "run"
    executor._write_cmd_card(job_directory)

    script = executor.script_path.read_text()
    assert executor.script_path.name == "slurm_job.sbatch"
    assert "#SBATCH --mem" not in script
    assert "#SBATCH --partition" not in script
    assert "#SBATCH --time=60" in script.splitlines()


@pytest.mark.fast
def test_execute(fake_slurm, job_directory, caplog):
    """The command is run by a job, whose output is surfaced into the log."""
    executor = _create_executor(
        'echo "hello from the job, $OMP_NUM_THREADS threads"', job_directory
    )

    with caplog.at_level(logging.INFO):
        assert executor.execute() == 0

    assert executor.job_id == 42
    assert "hello from the job, 2 threads" in caplog.text
    assert "command rc=0" in executor.output_path.read_text()
    assert executor.exit_code_path.read_text().strip() == "0"


@pytest.mark.fast
def test_execute_failure(fake_slurm, job_directory, caplog):
    """The exit code of a failed command is returned, or raised if checked."""
    executor = _create_executor("bash -c 'exit 3'", job_directory)

    with caplog.at_level(logging.ERROR):
        assert executor.execute() == 3
    assert "exited with code 3" in caplog.text

    with pytest.raises(subprocess.CalledProcessError) as error:
        executor.execute(check_subprocess=True)
    assert error.value.returncode == 3


@pytest.mark.fast
def test_execute_failed_setup_command(fake_slurm, job_directory):
    """A failed setup command stops the job with its exit code."""
    executor = _create_executor(
        "touch command_was_run",
        job_directory,
        setup_commands=["bash -c 'exit 4'"],
    )

    assert executor.execute() == 4
    assert not (job_directory / "command_was_run").exists()


@pytest.mark.fast
def test_execute_without_disk_space(fake_slurm, job_directory):
    """A job lacking free disk space fails at once with a clear message."""
    executor = _create_executor(
        "touch command_was_run", job_directory, min_free_disk_space=10**9
    )

    assert executor.execute() == 2
    assert not (job_directory / "command_was_run").exists()
    assert "ERROR disk" in executor.output_path.read_text()


@pytest.mark.fast
def test_execute_killed_job(fake_slurm, job_directory, monkeypatch, caplog):
    """A job ending without writing its exit code has failed, and its final state is
    logged."""
    monkeypatch.setenv("FAKE_SBATCH_NO_RUN", "1")
    executor = _create_executor("true", job_directory)

    with caplog.at_level(logging.ERROR):
        assert executor.execute() == 1

    assert "state OUT_OF_MEMORY" in caplog.text


@pytest.mark.fast
def test_execute_rejected_job(fake_slurm, job_directory, monkeypatch, caplog):
    """A job rejected by sbatch is not waited for."""
    monkeypatch.setenv("FAKE_SBATCH_REJECT", "1")
    executor = _create_executor("true", job_directory)

    with caplog.at_level(logging.ERROR):
        assert executor.execute() == 1

    assert executor.job_id == -1
    assert "Memory specification can not be satisfied" in caplog.text


@pytest.mark.fast
def test_interruption_cancels_the_job(fake_slurm, job_directory, monkeypatch):
    """An interruption while waiting for the job cancels it."""
    executor = _create_executor("true", job_directory)

    def interrupt():
        raise KeyboardInterrupt

    monkeypatch.setattr(executor, "_wait_for_job", interrupt)

    with pytest.raises(KeyboardInterrupt):
        executor.execute()

    assert (fake_slurm / "scancel_calls").read_text().strip() == "42"


@pytest.mark.fast
def test_wait_for_job(job_directory, monkeypatch):
    """The job is waited for while it is in an active state, or its state is
    unknown."""
    executor = _create_executor("true", job_directory, convergence_live_tail=False)
    states = iter(["PENDING", "UNKNOWN", "RUNNING", "COMPLETING", ""])
    monkeypatch.setattr(executor, "_get_state", lambda: next(states))
    fetches = []
    monkeypatch.setattr(
        executor, "_fetch_convergence_safely", lambda: fetches.append(1)
    )

    executor._wait_for_job()

    assert next(states, "exhausted") == "exhausted"
    # Only once the job is finished, without live tail.
    assert len(fetches) == 1


@pytest.mark.fast
def test_chain_executor_command():
    """The chain executor runs the chain job with the current interpreter."""
    assert SlurmChainExecutor()._command_template == get_chain_command()
    assert SlurmChainExecutor("my command")._command_template == "my command"


def _slurm_is_available() -> bool:
    if shutil.which("sbatch") is None:
        return False
    return subprocess.run(["sinfo"], capture_output=True, check=False).returncode == 0


@pytest.mark.medium_slow
@pytest.mark.skipif(not _slurm_is_available(), reason="Slurm is not available.")
def test_smoke_chain_through_slurm(tmp_wd):
    """Smoke test: the chain of a model runs in a job of the real Slurm."""
    reference = create_model(
        "MockExternalSoftware",
        "LC1",
        directory_archive_root="reference_archive",
        directory_scratch_root="reference_scratch",
    )
    reference.cache = None
    expected = reference.execute()

    model = create_model("MockExternalSoftware", "LC1")
    model.cache = None
    executor = SlurmChainExecutor()
    executor.set_options(
        SlurmUserJobSettings(
            job_name="vimseo_smoke",
            max_wall_clock_time=0.1,
            memory="1G",
            poll_interval=1.0,
        )
    )
    model.set_chain_executor(executor)
    output_data = model.execute()

    assert executor.job_id > 0
    assert output_data[MetaDataNames.error_code][0] == 0
    assert_array_equal(output_data["y1"], expected["y1"])
