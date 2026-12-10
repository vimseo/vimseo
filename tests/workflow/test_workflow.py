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

from vimseo.workflow import WORKFLOW_LIB_DIR
from vimseo.workflow.workflow import Workflow


def test_workflow_from_json(tmp_wd):
    """Check that a workflow can be instantiated from a json file and executed.

    The directory of the file read by its reader analysis node is set beforehand, as
    the ``workflow_executor`` does.
    """
    workflow = Workflow.from_json_path(
        WORKFLOW_LIB_DIR / "parameter_space_reader__model__sensitivity_workflow.json"
    )
    workflow._set_input_file_dir_path(WORKFLOW_LIB_DIR)
    assert workflow.steps[
        "ParameterSpaceReader"
    ].analysis_node_settings.directory_path == str(WORKFLOW_LIB_DIR)
    output_data = workflow.execute()
    assert set(output_data.keys()) == {"ps1", "m1", "indices1"}
    assert set(output_data["indices1"].mu_star["y1"][0]) == {"x1", "x2"}
