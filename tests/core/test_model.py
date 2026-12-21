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

import re
import subprocess
from math import inf
from pathlib import Path

import numpy as np
import pytest
from gemseo.core.grammars.errors import InvalidDataError
from numpy import array
from numpy import atleast_1d
from numpy.testing import assert_allclose
from numpy.testing import assert_array_equal

from vimseo.api import create_model
from vimseo.core.base_integrated_model import IntegratedModel
from vimseo.core.model_metadata import DEFAULT_METADATA
from vimseo.core.model_metadata import MetaDataNames
from vimseo.core.pre_run_post_model import PreRunPostModel
from vimseo.job_executor.base_user_job_options import BaseUserJobSettings
from vimseo.problems.mock import X1_DEFAULT_VALUE
from vimseo.problems.mock.mock_pre_run_post.mock_components_lc1 import MockPost_LC1
from vimseo.problems.mock.mock_pre_run_post.mock_components_lc2 import MockPost_LC2
from vimseo.problems.mock.mock_pre_run_post.mock_with_material import (
    MockModelWithMaterial,
)
from vimseo.problems.mock.mock_reference_data.mock_main_reference_functions import (
    mock_model_lc1_overall_function,
)
from vimseo.problems.mock.mock_reference_data.mock_main_reference_functions import (
    mock_model_lc2_overall_function,
)
from vimseo.utilities.test_utils import check_model_outputs

JOB_NAME = "DummyJobDir"


def test_check_data_flow(tmp_wd):
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    expected = {
        "model_inputs": [
            "x1_maximum_only",
            "x1",
            "x1_minimum_only",
            "x1_no_bounds",
        ],
        "model_outputs": ["y1", *model.get_metadata_names()],
        "MockPre_LC1": {
            "inputs": [
                "x1_maximum_only",
                "x1",
                "x1_minimum_only",
                "x1_no_bounds",
                "error_code",
            ],
            "outputs": ["x2", "error_code"],
        },
        "MockRun": {
            "inputs": ["x2", "error_code"],
            "outputs": ["y0", "error_code"],
        },
        "MockPost_LC1": {
            "inputs": ["y0", "error_code"],
            "outputs": ["y1", "error_code"],
        },
    }
    # Every component declares an optional error code, as input and output, but the
    # error code is not an input of the model.

    for io_key in ["model_inputs", "model_outputs"]:
        assert set(expected[io_key]) == set(model.get_dataflow()[io_key])
    for component_name in ["MockPre_LC1", "MockRun", "MockPost_LC1"]:
        for io_key in ["inputs", "outputs"]:
            assert set(expected[component_name][io_key]) == set(
                model.get_dataflow()[component_name][io_key]
            )


@pytest.mark.parametrize("load_case", ["LC1", "LC2"])
def test_execute(tmp_wd, load_case):
    """Check that after model execution, the output value is coherent regarding the
    default inputs."""
    expected_outputs = {
        "y1": atleast_1d(mock_model_lc1_overall_function(X1_DEFAULT_VALUE))
    }
    if load_case == "LC2":
        expected_outputs["y1_2"] = atleast_1d(
            mock_model_lc2_overall_function(X1_DEFAULT_VALUE, 0.0)[1]
        )
    model = check_model_outputs(
        "MockModel", load_case, {}, expected_outputs, relative_tolerance=1e-12
    )
    assert (
        model.default_input_data["x1"] == model._pre_processor.default_input_data["x1"]
    )


def test_metadata_added_to_outputs(tmp_wd):
    """Check that metadata variables are added as output data of the model."""
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    model.execute()
    out = model.get_output_data_names()
    assert set(out) == {"y1", *list(DEFAULT_METADATA.keys())}


def test_set_n_cpus(tmp_wd):
    """Check that the number of CPUs of the run component can be set (#71)."""
    model = create_model("MockExternalSoftware", "LC1")
    job_executor = model.run.job_executor
    job_executor.options["job_name"] = "my_job"
    model.set_n_cpus(4)
    assert model.run.n_cpus == 4
    assert model.n_cpus == 4
    assert model.run.job_executor is job_executor
    # The other options are kept.
    assert job_executor.options["job_name"] == "my_job"


def test_set_n_cpus_without_job_executor(tmp_wd):
    """Check that a model whose run component has no job executor raises an error."""
    model = create_model("MockModel", "LC1")
    with pytest.raises(ValueError, match="has no job executor"):
        model.set_n_cpus(2)


def test_metadata_vars_from_outputs(tmp_wd):
    """Check that metadata are removed when asked so."""
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    model.execute()
    out = model.get_output_data_names(remove_metadata=True)
    assert set(out) == {
        "y1",
    }


@pytest.mark.parametrize(
    ("var_name", "value", "error_msg"),
    [
        (
            "x1",
            1.6,
            (
                "Grammar MockPre_LC1_discipline_input: validation failed.\n"
                "error: data.x1[0] must be smaller than or equal to 1.5"
            ),
        ),
        (
            "x1",
            -1.1,
            (
                "Grammar MockPre_LC1_discipline_input: validation failed.\n"
                "error: data.x1[0] must be bigger than or equal to -1.0"
            ),
        ),
    ],
)
def test_bounds_checking(tmp_wd, var_name, value, error_msg):
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    var_name = "x1"
    with pytest.raises(InvalidDataError) as exc_info:
        model.execute({var_name: array([value])})
    assert str(exc_info.value) == error_msg


def test_no_bounds_definition(tmp_wd):
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    assert model.lower_bounds == {"x1": -1.0, "x1_minimum_only": -3.0}
    assert model.upper_bounds == {"x1": 1.5, "x1_maximum_only": 2.0}
    assert model.input_space == {
        "x1": [-1.0, 1.5],
        "x1_maximum_only": [-inf, 2.0],
        "x1_minimum_only": [-3.0, inf],
        "x1_no_bounds": [-inf, inf],
    }


def test_with_material_file(tmp_wd):
    """Check that for a model with a material file, material properties can be passed as
    inputs and be available as input for the pre and run components."""
    e1_value = atleast_1d(1.4e5)
    m = MockModelWithMaterial("LC1")
    m.execute({"E1": e1_value})
    assert_allclose(m.get_input_data()["E1"], e1_value)
    assert_allclose(m._chain.get_input_data()["E1"], e1_value)
    assert_allclose(m._pre_processor.get_input_data()["E1"], e1_value)
    assert_allclose(m.run.get_input_data()["E1"], e1_value)


def test_metadata(tmp_wd):
    """Test that internal data (used for metadata) are in the output grammar with correct
    values."""
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    for k in model.get_metadata_names():
        assert k in model.output_grammar.names
    model.execute()
    output_data = model.get_output_data()

    for k in MetaDataNames:
        assert k in output_data, k

    assert output_data[MetaDataNames.model][0] == "MockModel"
    assert output_data[MetaDataNames.load_case][0] == "LC1"
    # The post-processor of the model returns a zero error code.
    assert output_data[MetaDataNames.error_code][0] == 0
    assert output_data[MetaDataNames.description][0] == ""
    assert output_data[MetaDataNames.job_name][0] == ""
    assert len(output_data[MetaDataNames.persistent_result_files]) == 1
    assert output_data[MetaDataNames.n_cpus][0] == 0
    assert isinstance(output_data[MetaDataNames.date][0], np.str_)

    assert output_data[MetaDataNames.cpu_time][0] >= 0.0
    assert isinstance(output_data[MetaDataNames.user][0], np.str_)
    assert isinstance(output_data[MetaDataNames.machine][0], np.str_)
    assert isinstance(output_data[MetaDataNames.vims_git_version][0], np.str_)
    assert isinstance(output_data[MetaDataNames.directory_archive_root][0], np.str_)
    # The job directory is named by the run_id, in the default study.
    assert Path(output_data[MetaDataNames.directory_archive_job][0]) == Path(
        "default_archive/default_study/MockModel/LC1",
        output_data[MetaDataNames.run_id][0],
    )
    assert output_data[MetaDataNames.status][0] == "FINISHED"
    assert isinstance(output_data[MetaDataNames.directory_scratch_root][0], np.str_)
    assert output_data[MetaDataNames.directory_scratch_job][0] == ""


def test_set_subprocess_checking(tmp_wd):
    """Check that the subprocess checking is modified in all model components."""
    model = create_model("MockModel", "LC1", check_subprocess=True)
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    for c in model._chain.disciplines:
        assert c._check_subprocess


def test_model_description(tmp_wd):
    """Check model description."""
    model = create_model("BendingTestAnalytical", "Cantilever")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    description = model.description
    assert description.name == model.name
    assert id(description.load_case) == id(model.load_case)
    assert description.summary == model.SUMMARY

    for component_name in [
        "model_inputs",
        "model_outputs",
        model._pre_processor.name,
        model.run.name,
        model._post_processor.name,
    ]:
        assert component_name in description.dataflow

    assert set(description.default_inputs.keys()) == {
        group_name.value for group_name in PreRunPostModel.InputGroupNames
    }
    assert isinstance(
        description.default_inputs[PreRunPostModel.InputGroupNames.GEOMETRICAL_VARS][
            "height"
        ],
        list,
    )


def test_input_names_groups():
    """Check that the input variable names are split by geometrical, boundary conditions,
    material and numerical parameters."""
    model = create_model("BendingTestAnalytical", "Cantilever")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    assert not set(model.numerical_variable_names)
    assert set(model.material_variable_names) == {"young_modulus", "nu_p"}
    assert set(model.boundary_condition_variable_names) == {
        "imposed_displacement",
        "relative_load_location",
    }
    assert set(model.geometrical_variable_names) == {"length", "width", "height"}


@pytest.mark.parametrize(
    ("model_name", "load_case", "user_job_options"),
    [
        ("MockExternalSoftware", "LC1", BaseUserJobSettings(n_cpus=4)),
    ],
)
def test_set_job_options(tmp_wd, model_name, load_case, user_job_options):
    """Check that the job options can be modified and correctly set into account."""
    model = create_model(model_name, load_case)
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    assert model.run.n_cpus == 1
    model.run.job_executor.set_options(user_job_options)
    assert model.run.job_executor.options["n_cpus"] == 4
    assert model.run.n_cpus == 4
    model.execute()
    assert model.run.job_executor.options["n_cpus"] == 4


def test_set_bounds(tmp_wd):
    """Check that model bounds are set from material bounds."""
    model = create_model("MockModelWithMaterial", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    assert (
        model.lower_bounds["E1"]
        == model.material.material_relations[0].properties[0].lower_bound
    )
    assert (
        model.upper_bounds["E1"]
        == model.material.material_relations[0].properties[0].upper_bound
    )


def test_grammar_nb_items(tmp_wd):
    """Check that the number of items is taken into account."""
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    msg = "data.x1 must contain less than or equal to 1 items"
    with pytest.raises(InvalidDataError, match=re.escape(msg)):
        model.execute({"x1": array([0.5, 0.5])})


def test_with_namespace_on_input(tmp_wd):
    """Check that an ``PreRunPostModel`` with namespaces return the same results as
    without namespaces."""

    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    reference_model = create_model(
        "MockModel", "LC1", cache_file_path="reference_model_cache.hdf"
    )
    model.add_namespace_to_input("x1", "pre")

    x1 = 1.05 * reference_model.default_input_data["x1"]
    data_reference = reference_model.execute({"x1": x1})
    data = model.execute({"pre:x1": x1})
    assert_array_equal(data_reference["y1"], data["y1"])
    model.EXTRA_INPUT_GRAMMAR_CHECK = False


def test_input_grammar_extras(tmp_wd):
    """Check that executing a model on variables that are not in the input grammar
    raiseas an error."""
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    msg = (
        "Input ['foo'] are not defined in the input grammar.Input grammar names are "
        "['x1', 'x1_maximum_only', 'x1_minimum_only', 'x1_no_bounds']."
    )
    with pytest.raises(KeyError, match=re.escape(msg)):
        model.execute({"foo": atleast_1d(0.0)})
    model.EXTRA_INPUT_GRAMMAR_CHECK = False


def test_run_property_returns_first_component(tmp_wd):
    """The base ``run`` property returns the single component of the chain."""
    model = create_model("MockModelPersistent", "LC1")
    assert model.run is model._chain.disciplines[0]


def test_auto_get_file_not_found_raises(tmp_wd):
    """Searching for a non-existing file suffix raises."""
    model = create_model("MockModel", "LC1")
    with pytest.raises(FileNotFoundError, match="No files with suffix"):
        model.auto_get_file(".nonexistent_suffix")


@pytest.mark.parametrize(
    ("model_name", "load_case"),
    [("MockModel", "LC2"), ("BendingTestAnalytical", "Cantilever")],
)
def test_error_code_from_component(tmp_wd, model_name, load_case):
    """Check that the error code returned by a component reaches the metadata."""
    model = create_model(model_name, load_case)
    model.cache = None
    model.execute()
    assert model.get_output_data()[MetaDataNames.error_code][0] == 0


def test_error_code_non_zero(tmp_wd, monkeypatch):
    """Check that a non-zero error code returned by a component reaches the
    metadata."""
    monkeypatch.setattr(MockPost_LC2, "ERROR_VALUE", 3)
    model = create_model("MockModel", "LC2")
    model.cache = None
    model.execute()
    assert model.get_output_data()[MetaDataNames.error_code][0] == 3


def test_error_code_default(tmp_wd, monkeypatch):
    """Check that the error code is the default one when no component returns it."""
    run = MockPost_LC1._run

    def run_without_error_code(self, input_data):
        output_data = run(self, input_data)
        del output_data[MetaDataNames.error_code.value]
        return output_data

    monkeypatch.setattr(MockPost_LC1, "_run", run_without_error_code)
    model = create_model("MockModel", "LC1")
    model.cache = None
    model.execute()
    assert (
        model.get_output_data()[MetaDataNames.error_code][0]
        == IntegratedModel._ERROR_CODE_DEFAULT
    )


@pytest.mark.parametrize(
    ("version", "git_output", "expected"),
    [
        # A tagged release: git is not called.
        ("0.1.7", None, "0.1.7"),
        # Not a tagged release: the git commit.
        ("0.1.8.dev25+g04543d44e", b"04543d44e0\n", "04543d44e0"),
        ("0.1.7+d20261023", b"04543d44e0\n", "04543d44e0"),
        # Not a tagged release and git unavailable: the installed version.
        ("0.1.8.dev25+g04543d44e", OSError("git"), "0.1.8.dev25+g04543d44e"),
        (
            "0.1.8.dev25+g04543d44e",
            subprocess.CalledProcessError(128, "git"),
            "0.1.8.dev25+g04543d44e",
        ),
    ],
)
def test_vimseo_version(monkeypatch, version, git_output, expected):
    """Check the version of VIMSEO stored in the model metadata."""
    import vimseo
    from vimseo.core import base_integrated_model

    def check_output(*args, **kwargs):
        if git_output is None:
            msg = "git must not be called for a tagged release."
            raise AssertionError(msg)
        if isinstance(git_output, Exception):
            raise git_output
        return git_output

    monkeypatch.setattr(vimseo, "__version__", version)
    monkeypatch.setattr(base_integrated_model.subprocess, "check_output", check_output)
    base_integrated_model._get_vimseo_version.cache_clear()
    try:
        assert base_integrated_model._get_vimseo_version() == expected
    finally:
        base_integrated_model._get_vimseo_version.cache_clear()


def test_run_component(tmp_wd):
    """Check that the run component is found by its flag, not by its position (#84)."""
    model = create_model("MockModel", "LC1")
    run_processor = model._run_processor
    assert model.run is run_processor
    assert run_processor.is_run_component
    assert not model._pre_processor.is_run_component

    model._pre_processor.is_run_component = True
    with pytest.raises(ValueError, match="has several run components"):
        model.run  # ruff: ignore[useless-expression]


def test_run_component_defaults_to_the_first_component(tmp_wd):
    """Check that a model without run component flag runs its first component."""
    model = create_model("MockCurves", "Dummy")
    assert model.run is model._chain.disciplines[0]


def _rename_cached_output(entry_outputs, name):
    """Rename an output of a cache entry, as a renaming of the model output would."""
    entry_outputs.move(name, f"old_{name}")


def _remove_cached_output(entry_outputs, name):
    """Remove an output of a cache entry, as an addition of a model output would."""
    del entry_outputs[name]


@pytest.mark.parametrize("make_stale", [_rename_cached_output, _remove_cached_output])
def test_stale_cache(tmp_wd, caplog, make_stale):
    """Check that a cache whose outputs do not match the output grammar any more is
    backed up, cleared and filled again, instead of failing."""
    import h5py

    cache_path = tmp_wd / "cache.hdf"
    create_model("MockModel", "LC1", cache_file_path=cache_path).execute()
    with h5py.File(cache_path, "a") as file:
        entry_outputs = next(iter(file["node"].values()))["outputs"]
        make_stale(entry_outputs, MetaDataNames.analysis_node_run_id.value)

    model = create_model("MockModel", "LC1", cache_file_path=cache_path)
    model.execute()

    assert "do not match its output grammar" in caplog.text
    assert len(list(tmp_wd.glob("cache.stale-*.hdf"))) == 1
    assert len(model.cache) == 1
    entry = model.cache.last_entry
    assert MetaDataNames.analysis_node_run_id in entry.outputs

    # The repaired cache is used.
    caplog.clear()
    model.execute()
    assert "do not match" not in caplog.text
    assert len(model.cache) == 1
