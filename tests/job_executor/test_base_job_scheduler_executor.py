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

from vimseo.job_executor.job_scheduler.base_job_scheduler_executor import (
    BaseJobSchedulerExecutor,
)


class _SchedulerExecutor(BaseJobSchedulerExecutor):
    """A job scheduler executor copying back the ``.sta`` and ``.odb`` files."""

    _COPY_BACK_PATTERNS = (r"\.sta$", r"\.odb$")


@pytest.fixture
def executor(tmp_path):
    """A job scheduler executor with a job directory and a scheduler-side one."""
    job_executor = _SchedulerExecutor("")
    job_executor._job_directory = tmp_path / "job"
    job_executor._job_directory.mkdir()
    job_executor._job_scheduler_job_directory = str(tmp_path / "scheduler")
    (tmp_path / "scheduler").mkdir()
    return job_executor


def test_copy_back_output_files(executor, tmp_path):
    """The files matching a copy-back pattern are copied to the job directory, even
    when the scheduler-side job directory is given as a string."""
    for name in ("job.sta", "job.odb", "job.com"):
        (tmp_path / "scheduler" / name).write_text(name)

    executor._copy_back_output_files()

    assert sorted(path.name for path in executor._job_directory.iterdir()) == [
        "job.odb",
        "job.sta",
    ]


def test_reset_run_state(executor):
    """The state of the previous run is discarded."""
    executor._job_id = 12
    executor._convergence_cursors = {"sta": 3}

    executor._reset_run_state()

    assert executor.job_scheduler_job_directory == ""
    assert executor._job_id == -1
    assert executor._convergence_cursors == {}


def test_convergence_source_directory(executor, tmp_path):
    """The convergence files are read in the scheduler-side job directory, once
    known."""
    assert executor._convergence_source_directory == tmp_path / "scheduler"
    executor._reset_run_state()
    assert executor._convergence_source_directory == executor._job_directory


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("_set_job_scheduler_job_directory", ()),
        ("_write_cmd_card", ("job_directory",)),
        ("_read_n_available_tokens", ("lic.info",)),
    ],
)
def test_methods_to_implement(method, args):
    """A derived class not needing a method can be instantiated, and the method
    raises when called."""
    with pytest.raises(NotImplementedError):
        getattr(BaseJobSchedulerExecutor(""), method)(*args)


def test_get_n_available_tokens(executor, monkeypatch, tmp_path):
    """The license server is requested, and its answer read from lic.info."""
    calls = []
    monkeypatch.setattr(
        "vimseo.job_executor.job_scheduler.base_job_scheduler_executor.subprocess"
        ".check_call",
        lambda cmd, **kwargs: calls.append((cmd, kwargs["cwd"])),
    )
    monkeypatch.setattr(executor, "_LICENSE_SERVER_INFO_REQUEST", "lmstat > lic.info")
    monkeypatch.setattr(
        executor,
        "_read_n_available_tokens",
        lambda path: 7 if path.name == "lic.info" else 0,
    )

    assert executor._get_n_available_tokens(tmp_path) == 7
    assert calls == [("lmstat > lic.info", tmp_path)]
