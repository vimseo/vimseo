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

"""Tests of the archiving of the simulations derived from another one."""

from __future__ import annotations

import pytest
from numpy import array
from numpy import linspace
from numpy.testing import assert_allclose

from vimseo.api import create_model
from vimseo.api import load_model_results
from vimseo.api import open_model_results
from vimseo.api import search_model_results
from vimseo.core.model_metadata import MetaDataNames

pytestmark = pytest.mark.fast

ABSCISSA = "position_profile_for_deflection"
OUTPUT = "deflection_profile"
FIGURE = f"{OUTPUT}_vs_{ABSCISSA}"


@pytest.fixture(params=["DirectoryArchive", "MlflowArchive"])
def archive(request, tmp_wd):
    """The settings of an archive, for each backend."""
    if request.param == "MlflowArchive":
        pytest.importorskip("mlflow")
    return {
        "archive_manager": request.param,
        "directory_archive_root": tmp_wd / "archive",
    }


def _create_model(archive, **options):
    return create_model("BendingTestAnalytical", "Cantilever", **archive, **options)


def _archive_derivatives(model, output_data, names=("height[0]", "width[0]")):
    """Archive a derived simulation per input, and return the run_id of all."""
    parent = str(output_data[MetaDataNames.run_id][0])
    children = [
        model.archive_derived_simulation(
            {
                ABSCISSA: output_data[ABSCISSA],
                OUTPUT: linspace(0.0, i + 1.0, output_data[OUTPUT].size),
            },
            parent,
            derivative_wrt=name,
            cpu_time=2.0,
            description="derivatives",
        )
        for i, name in enumerate(names)
    ]
    return parent, children


def test_derivatives(archive):
    """The derived simulations are found from their parent, then loaded."""
    model = _create_model(archive)
    parent, children = _archive_derivatives(model, model.execute())
    other = str(model.execute({"height": array([45.0])})[MetaDataNames.run_id][0])

    # The simulations of the model only, by default, even after a filter.
    results = open_model_results(**archive)
    assert {result.run_id for result in results} == {parent, other}
    assert len(open_model_results(**archive, derivative_order=1)) == 2
    assert len(open_model_results(**archive, derivative_order=None)) == 4
    derived = results.filter(run_id=parent).derivatives(parent)
    assert set(derived.summaries["run_id"]) == set(children)
    assert set(derived.summaries["derivative_wrt"]) == {"height[0]", "width[0]"}
    assert len(results.derivatives(other)) == 0

    result = load_model_results(children[1], **archive)[0]
    assert result.parent_run_id == parent
    assert result.derivative_wrt == "width[0]"
    assert result.derivative_order == 1
    assert result.status == "FINISHED"
    assert result.scalars["height"] == model.default_input_data["height"][0]
    assert_allclose(result.curves[FIGURE].y[-1], 2.0)

    nominal = load_model_results(parent, **archive)[0]
    assert nominal.parent_run_id == nominal.derivative_wrt == ""
    assert nominal.derivative_order == 0


def test_search_with_query(archive):
    """The search returns the order 0 by default, and queries the link."""
    model = _create_model(archive)
    parent, children = _archive_derivatives(model, model.execute())
    found = search_model_results(
        **archive, derivative_order=1, query=f"parent_run_id == '{parent}'"
    )
    assert {summary["run_id"] for summary in found} == set(children)
    assert {summary["cpu_time"] for summary in found} == {2.0}
    found = search_model_results(**archive)
    assert [summary["run_id"] for summary in found] == [parent]


def test_plot(archive):
    """The figure of a derived simulation is labelled as a derivative."""
    model = _create_model(archive)
    _, children = _archive_derivatives(model, model.execute())
    figures = load_model_results(children[0], **archive)[0].plot()
    # The other figures of the model need outputs that the derived simulation lacks.
    assert list(figures) == [FIGURE]
    label = figures[FIGURE].layout.yaxis.title.text
    assert label.startswith("d(")
    assert label.endswith("/ d(height[0])")


def test_not_in_the_caches(archive, tmp_wd):
    """The derivatives never replace the outputs of the model."""
    model = _create_model(archive)
    output_data = model.execute()
    expected = output_data[OUTPUT].copy()
    _archive_derivatives(model, output_data)

    results = open_model_results(**archive, derivative_order=None)
    cache = results.to_cache(tmp_wd / "results.hdf")
    assert len(cache) == 1

    model = _create_model(archive)
    assert len(model.create_cache_from_archive()) == 1
    assert_allclose(model.execute()[OUTPUT], expected)


def test_current_job_is_kept(archive):
    """The result of the parent is neither overwritten nor replaced as the current one."""
    model = _create_model(archive, job_name="my_job")
    output_data = model.execute()
    job_directory = model.archive_manager.job_directory
    parent, children = _archive_derivatives(model, output_data)

    assert len(children) == 2
    assert model.archive_manager.job_directory == job_directory
    assert model.archive_manager.run_name == "my_job"
    current = model.archive_manager.get_result()
    assert current["outputs"][MetaDataNames.run_id][0] == parent


def test_persistency_policy(tmp_wd):
    """Nothing is archived when the successful simulations are not."""
    archive = {"directory_archive_root": tmp_wd / "archive"}
    model = _create_model(archive, directory_archive_persistency="DELETE_ALWAYS")
    _, children = _archive_derivatives(model, model.execute())
    assert children == ["", ""]
    assert open_model_results(**archive).summaries.empty


def test_parent_from_the_cache(archive, tmp_wd):
    """The parent may come from the cache, in a model which was never executed."""
    options = {"cache_file_path": tmp_wd / "cache.hdf"}
    run_id = _create_model(archive, **options).execute()[MetaDataNames.run_id][0]
    model = _create_model(archive, **options)
    parent, children = _archive_derivatives(model, model.execute())
    assert parent == run_id
    result = load_model_results(children[0], **archive)[0]
    assert result.metadata.report["error_code"] == 0
