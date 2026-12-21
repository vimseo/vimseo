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

import logging
import socket
import subprocess
import sys
from collections import defaultdict
from copy import copy
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime
from datetime import timezone
from functools import cache
from pathlib import Path
from re import match
from shutil import copy2
from subprocess import CalledProcessError
from time import time
from typing import TYPE_CHECKING
from typing import Any
from typing import ClassVar

import numpy as np
from gemseo import READ_ONLY_EMPTY_DICT
from gemseo.caches.hdf5_cache import HDF5Cache
from gemseo.caches.simple_cache import SimpleCache
from gemseo.core.chains.chain import MDOChain
from gemseo.core.discipline.base_discipline import CacheType
from gemseo.core.discipline.discipline import Discipline
from gemseo.core.execution_status import ExecutionStatus
from gemseo.core.grammars.json_grammar import JSONGrammar
from gemseo.datasets.dataset import Dataset
from gemseo.post.dataset.scatter_plot_matrix import ScatterMatrix
from matplotlib.image import imread
from matplotlib.pyplot import imshow
from numpy import array
from numpy import asarray
from numpy import inf
from pandas import DataFrame
from strenum import StrEnum

import vimseo
from vimseo.analysis_nodes.post_analysis_nodes.plot_parameters import Plot
from vimseo.analysis_nodes.post_analysis_nodes.plot_parameters import merge_plots
from vimseo.core.constructor_inputs import pop_constructor_arguments
from vimseo.core.constructor_inputs import record_constructor_arguments
from vimseo.core.context_inputs import ContextInputNames
from vimseo.core.context_inputs import is_same_value
from vimseo.core.context_inputs import to_input_value
from vimseo.core.gemseo_discipline_wrapper import GemseoDisciplineWrapper
from vimseo.core.load_case_factory import LoadCaseFactory
from vimseo.core.model_cache import ModelCache
from vimseo.core.model_description import ModelDescription
from vimseo.core.model_metadata import DEFAULT_METADATA
from vimseo.core.model_metadata import MetaData
from vimseo.core.model_metadata import MetaDataNames
from vimseo.core.model_settings import IntegratedModelSettings
from vimseo.core.run_context import current_analysis_node_run
from vimseo.core.run_context import new_run_id
from vimseo.core.run_context import record_simulation_from_outputs
from vimseo.material.material import Material
from vimseo.material.material_registry import resolve_material
from vimseo.storage_management import get_archive_class
from vimseo.storage_management import run_kind
from vimseo.storage_management.scratch_storage import DirectoryScratch
from vimseo.utilities.json_grammar_utils import check_material_bounds
from vimseo.utilities.json_grammar_utils import load_input_bounds
from vimseo.utilities.plotting_utils import superpose_curves
from vimseo.utilities.user import get_user_name

if TYPE_CHECKING:
    from collections.abc import Iterable
    from collections.abc import Mapping
    from collections.abc import Sequence

    from gemseo.core.discipline.discipline_data import DisciplineData
    from gemseo.typing import StrKeyMapping
    from numpy import ndarray
    from plotly.graph_objs import Figure

    from vimseo.core.components.external_software_component import BaseComponent
    from vimseo.core.load_case import LoadCase
    from vimseo.storage_management.directory_storage import DirectoryArchive

LOGGER = logging.getLogger(__name__)


def _is_release_version(version: str) -> bool:
    """Return whether a version of VIMSEO is a tagged release.

    The version is computed by setuptools_scm: a tagged release, e.g. ``0.1.7``, has
    neither a development part (``.devN``, the code is ahead of the last tag) nor a
    local part (``+...``, e.g. the working tree has uncommitted changes).

    Args:
        version: The version.

    Returns:
        Whether the version is a tagged release.
    """
    return ".dev" not in version and "+" not in version


@cache
def _get_vimseo_version() -> str:
    """Return the version of the source code of VIMSEO.

    It is the installed version when it is a tagged release.
    Otherwise, it is the git commit checked out in the source directory of VIMSEO,
    which is exact even for an editable install, whose version is computed at
    installation; when git cannot give it, it is the installed version.

    It is computed once per process.

    Returns:
        The version of the source code of VIMSEO.
    """
    version = vimseo.__version__
    if _is_release_version(version):
        return version

    try:
        return (
            subprocess
            .check_output(
                ["git", "-C", str(Path(__file__).parent), "rev-parse", "HEAD"],
                stderr=subprocess.DEVNULL,
            )
            .decode("utf-8")
            .strip()
        )
    except (CalledProcessError, OSError):
        LOGGER.info(
            "VIMSEO is not a tagged release and its git commit cannot be determined: "
            "the model metadata stores its installed version %s.",
            version,
        )
        return version


class IntegratedModel(GemseoDisciplineWrapper):
    """A :class:`~.IntegratedModel` provides a consistent way to integrate
    mechanical
    models, ensuring that the variables used, the model validity range and a definition
    of how this model is verified are prescribed.

    An ``IntegratedModel`` executes a chain of components, themselves being
    GEMSEO disciplines.

    Model inputs and outputs are validated at each model execution through
    JSON grammars. The JSON files are located next to the model class file, or
    next to a parent class. Aside from the variable types, these grammars also
    describe the range of validity of each variable (when applicable)
    and a description of limitations and units.
    All input data are considered required. So the required field in the input JSON
    grammar files does not need to be filled.

    The figures that are plotted through :meth:`plot_results` are defined in class
    attribute ``PLOTS``.

    A model is executed by calling method :meth:`~IntegratedModel.execute`,
    to which can be possibly passed a dictionary to specify inputs.

    Variables that are not passed to this method keep their default value, which are
     defined in the pre-processor class constructor.
    All outputs of the model execution are available through
    :meth:`~.gemseo.core.discipline.MDODiscipline.get_output_data`.
    Model outputs can be plotted with :meth:`~IntegratedModel.plot_results`.
    By default, the model has a cache which avoids re-executing the model if the same
    input data have already been used. Default cache is a hdf file.
    Constructor arguments ``directory_scratch_persistency`` and
    ``directory_archive_persistency``
    allows to control the deletion policy of the job directories.
    If a component executes an external software through a subprocess, errors during the
    subprocess are captured by default and the simulation terminates with outputs filled
    with ``NaNs``. The error code output variable is set to 1.
    If constructor argument ``check_subprocess`` is set to ``True``,
    a blocking exception is raised in case of error during model execution,
    which is useful during the development of a model to get explicit error messages.

    For debugging or profiling activities, it may be useful to deactivate the cache.
    You can do this by running on a model instance: ``model.cache = None``.

    Notes:
        Since an ``IntegratedModel`` extends a
        `GEMSEO <https://gemseo.readthedocs.io/en/stable/index.html>`_
        :class:`~.gemseo.core.discipline.MDODiscipline`, it can be used as |gemseo|
        `discipline <https://gemseo.readthedocs.io/en/6.0.0/examples/api
        /plot_discipline.html#discipline>`_.
        Also, |gemseo| capabilities (MLearning, Optimisation) can be used on the model.

    Examples:
        >>> # Run a model with default values, each execution being stored in a unique
        >>> # directory. The archive and scratch persistency is customized.
        >>> # The manager for archiving the results is set to MLFlow.
        >>> from vimseo.api import create_model
        >>> from vimseo.core.model_settings import IntegratedModelSettings
        >>> model = create_model("BendingTestAnalytical", "Cantilever",
        >>>     model_options=IntegratedModelSettings(
        >>>         directory_archive_root=f"my_model_result",
        >>>         directory_scratch_root=f"my_scratch",
        >>>         directory_scratch_persistency=PersistencyPolicy.DELETE_ALWAYS,
        >>>         directory_archive_persistency=PersistencyPolicy.DELETE_IF_FAULTY,
        >>>         archive_manager="MlflowArchive",
        >>>     ),
        >>> )
        >>> model.execute()
    """

    class InputGroupNames(StrEnum):
        """The names of the input variable groups."""

        GEOMETRICAL_VARS = "geometrical variables"
        NUMERICAL_VARS = "numerical variables"
        BC_VARS = "boundary conditions variables"
        MATERIAL_VARS = "material variables"

    _job_name: str | None
    """The name of the directory of jobs executions."""

    __load_case: LoadCase
    """The load case."""

    _archive_manager: DirectoryArchive
    """Storage system for the archive files."""

    _scratch_manager: DirectoryScratch
    """Storage system for the scratch files."""

    job_description: str = ""
    """Free string description of the job to be executed, to be passed as a metadata
    result."""

    _ERROR_CODE_DEFAULT = -1
    """Default value of error_code."""

    MATERIAL_FILE: ClassVar[Path | str] = ""
    """The path to the json file defining the material values."""

    PLOTS: ClassVar[Sequence[Plot | tuple[str, ...]]] = []
    """The figures to plot from the model data.

    A figure is defined either by a tuple of variable names, the first one being the
    abscissa and the following ones the ordinates, or by a :class:`.Plot` when the
    lines shall be styled, drawn against a secondary ordinate axis or completed with
    horizontal reference lines.

    A load case can override or extend these figures by declaring its own ``PLOTS``
    class attribute. A load-case entry whose abscissa and first ordinate match a
    model entry replaces it in place; any other entry is appended. See
    :class:`.LoadCase` and :func:`.merge_plots`.

    Examples:
        >>> # A single line, and two lines sharing an abscissa.
        >>> PLOTS = [
        ...     ("strain_history", "stress_history"),
        ...     ("time", "energy_strain_history", "energy_damage_history"),
        ... ]

        >>> # A styled figure with a secondary ordinate axis and a custom abscissa
        >>> # label.
        >>> PLOTS = [
        ...     Plot(
        ...         x="displacement_history",
        ...         x_label="Displacement",
        ...         traces=[
        ...             Trace("force_history", style=LineStyle(color="blue")),
        ...             Trace(
        ...                 "crack_position_history",
        ...                 secondary_y=True,
        ...                 style=LineStyle(color="red", marker="."),
        ...             ),
        ...         ],
        ...         title="Crack propagation",
        ...     )
        ... ]
    """

    FIELDS_FROM_FILE: ClassVar[Mapping[str, str]] = {}

    SUMMARY: ClassVar[str] = ""
    """A brief description of the model (purpose, range of application, hypothesis,
    limitations, similar models)."""

    VERSION: ClassVar[str] = ""
    """The version of the model, to be changed when the results of the model change.

    It is the read-only input ``model_version`` of the model. So the results cached with
    another version are not used, and the archived simulations can be filtered by
    version. If empty, the model does not have this input. A subclass inherits the
    version of its parent class unless it declares its own."""

    SOLVER: ClassVar[str] = ""
    """The name of the solver run by the model, i.e. its key in ``config.solvers``.

    It is the read-only input ``solver`` of the model. If the configuration of the solver
    has a ``version``, it is the read-only input ``solver_version``. Both are read when
    the model is created. So the results cached with another version of the solver are not
    used, and the archived simulations can be filtered by them. If empty, the model does
    not have these inputs."""

    CONSTRUCTOR_INPUT_NAMES: ClassVar[Sequence[str]] = ()
    """The names of the arguments of the constructor which change the results.

    They are read-only inputs of the model, whose values are the ones given to the
    constructor, or their default values. So the results cached with another value are
    not used, and the archived simulations can be filtered by them. To compare several
    values, create one model per value; to vary a parameter in an analysis, make it an
    input of a component instead.

    An argument is a number, a string, a boolean, a path, a sequence of them or a
    dictionary, which is the item of an array of length one."""

    NUMERICAL_VARIABLE_NAMES: ClassVar[Sequence[str]] = []
    """The input variable names which are numerical parameters."""

    _MATERIAL_GRAMMAR_FILE: ClassVar[Path | str] = ""
    """The grammar to which the material should comply.

    If argument ``dynamic_material`` of :class:`IntegratedModel` constructor
    is set to ``True``, then the material grammar is dynamically defined from
    the material.
    """

    _LOAD_CASE_DOMAIN = ""
    """The domain to which the load case of this model are associated.

    Specifying a non-empty string means that the loaded load case is
    ``{_LOAD_CASE_DOMAIN}_{load_case_name}`` instead of ``{load_case_name}``.
    """

    _INDEX_DISC_OUTPUT_TO_REMOVE: ClassVar[Sequence[int]] = []
    """The output names of the disciplines in the ``IntegratedModel._chain``
    corresponding to these index are removed from the model output grammar."""

    auto_detect_grammar_files = False
    default_cache_type = Discipline.CacheType.HDF5
    default_grammar_type = Discipline.GrammarType.JSON

    @classmethod
    def _load_material(
        cls, material: str | Path | Material | None = None
    ) -> Material | None:
        """Return the material to build this model with.

        *material* overrides :attr:`.MATERIAL_FILE` and may be a material name, the path
        to a material JSON file, or an already-built :class:`.Material`; ``None`` falls
        back to the material the model class declares (itself possibly none). Shared with
        :class:`.PreRunPostModel`, which needs the same resolution one level earlier, to
        hand the material to its components.
        """
        if material is not None:
            return resolve_material(material)
        return (
            Material.from_json(cls.MATERIAL_FILE) if cls.MATERIAL_FILE != "" else None
        )

    def __init_subclass__(cls, **kwargs):
        """Check the class attributes of the model.

        Raises:
            AttributeError: When the model declares the removed attribute ``CURVES``.
            TypeError: When the version or the solver of the model is not a string, or
                the names of its constructor inputs are not a sequence of strings.
        """
        super().__init_subclass__(**kwargs)
        for attribute_name in ("VERSION", "SOLVER"):
            value = getattr(cls, attribute_name)
            if not isinstance(value, str):
                msg = (
                    f"The class attribute {attribute_name} of {cls.__name__} must be a "
                    f"string, not {value!r}."
                )
                raise TypeError(msg)
        names = cls.CONSTRUCTOR_INPUT_NAMES
        if isinstance(names, str) or not all(isinstance(name, str) for name in names):
            msg = (
                f"The class attribute CONSTRUCTOR_INPUT_NAMES of {cls.__name__} must be "
                f"a sequence of strings, not {names!r}."
            )
            raise TypeError(msg)
        if names:
            record_constructor_arguments(cls, IntegratedModel)
        if "CURVES" in cls.__dict__:
            msg = (
                f"The class attribute CURVES of {cls.__name__} has been replaced by "
                f"PLOTS: rename it. A tuple of variable names remains a valid plot "
                f"definition, and can now hold more than one ordinate name, e.g. "
                f'PLOTS = [("time", "energy", "work")].'
            )
            raise AttributeError(msg)

    def __init__(
        self,
        load_case_name: str,
        components: Iterable[BaseComponent],
        material: str | Path | Material | None = None,
        **options,
    ):
        options = IntegratedModelSettings(**options).model_dump()
        self.name = self.__class__.__name__
        self.__material = self._load_material(material)
        self._load_case = LoadCaseFactory().create(
            load_case_name, domain=self._LOAD_CASE_DOMAIN
        )

        if options["cache_file_path"] != "":
            self._cache_file_path = options["cache_file_path"]
            Path(self._cache_file_path).parent.mkdir(parents=True, exist_ok=True)
        else:
            self._cache_file_path = f"{self.name}_{self._load_case.name}_cache.hdf"

        super().__init__(name=self.__class__.__name__)

        self._job_name = options["job_name"]

        self._run_time = np.nan

        self._run_id = ""
        self._analysis_node_run_id = ""

        self._datetime = datetime.today()

        self._chain = MDOChain(components)

        # The error code of the model is the one returned by the chain of components,
        # so the last component must be able to return it.
        last_component = self._chain.disciplines[-1]
        if MetaDataNames.error_code.value not in last_component.output_grammar:
            msg = (
                f"The last component {last_component.name} of {self.name} does not "
                f"declare the output '{MetaDataNames.error_code.value}', so the model "
                f"could not report its error code. Derive this component from "
                f"BaseComponent."
            )
            raise TypeError(msg)

        self._scratch_manager = DirectoryScratch(
            root_directory=Path(options["directory_scratch_root"]),
            persistency=options["directory_scratch_persistency"],
            job_name=self._job_name,
            model_name=self.__class__.__name__,
            load_case_name=self._load_case.name,
        )

        archive_options = {
            "persistency": options["directory_archive_persistency"],
            "model_name": self.name,
            "load_case_name": self._load_case.name,
            "root_directory": Path(options["directory_archive_root"]),
            "job_name": self._job_name,
            "study_name": options["study_name"],
            "persistent_file_names": [
                names
                for c in self._chain.disciplines
                for names in c._PERSISTENT_FILE_NAMES
            ],
        }
        self._archive_manager = get_archive_class(options["archive_manager"])(
            **archive_options
        )

        chain_output_names = list(self._chain.output_grammar.names)
        disc_index_to_keep_outputs = [
            i
            for i in range(len(self._chain.disciplines))
            if i not in self._INDEX_DISC_OUTPUT_TO_REMOVE
        ]
        names_to_keep = [
            name
            for i in disc_index_to_keep_outputs
            for name in self._chain.disciplines[i].output_grammar.names
        ]
        for i in self._INDEX_DISC_OUTPUT_TO_REMOVE:
            for name in self._chain.disciplines[i].output_grammar.names:
                if name in chain_output_names and name not in names_to_keep:
                    chain_output_names.remove(name)
        self._chain.output_grammar.restrict_to(chain_output_names)

        self.input_grammar = deepcopy(self._chain.input_grammar)
        # Every component declares the upstream error code as an optional input;
        # nothing upstream of the first one produces it, so the chain exposes it as
        # an input. It is an output of the model, not an input.
        if MetaDataNames.error_code.value in self.input_grammar:
            del self.input_grammar[MetaDataNames.error_code.value]
        self.default_input_data = self._chain.default_input_data
        self._context_input_data = self.__create_context_input_data()
        self.input_grammar.update_from_data(self._context_input_data)
        self.default_input_data.update(self._context_input_data)
        for name in self.input_grammar.names:
            self.input_grammar.required_names.add(name)

        self.output_grammar.update_from_types(
            self._chain.output_grammar._get_names_to_types()
        )
        # ``update_from_types`` loses the item type of array-valued outputs (e.g.
        # a string array and a float array are both plain ``numpy.ndarray`` to
        # Python), silently turning e.g. a string output's grammar type into
        # "number" and making the discipline reject its own output at validation.
        # Refine those types from the wrapped disciplines' own JSON grammars,
        # which do preserve them (unlike the chain's coarser aggregate grammar).
        for discipline in self._chain.disciplines:
            if isinstance(discipline.output_grammar, JSONGrammar):
                excluded_names = set(discipline.output_grammar.names) - set(
                    chain_output_names
                )
                self.output_grammar.update(
                    discipline.output_grammar,
                    excluded_names=excluded_names,
                    merge=True,
                )
        self.output_grammar.update_from_data(DEFAULT_METADATA)
        for name in DEFAULT_METADATA:
            self.output_grammar.required_names.add(name)
        for field_name in self.FIELDS_FROM_FILE:
            self.output_grammar.update_from_data({field_name: array(["names"])})
            self.output_grammar.required_names.add(field_name)

        # Set the cache only once the input/output grammars have reached their
        # final state: ``set_cache`` builds data converters bound to the grammar
        # objects as they are at this point, and ``self.input_grammar`` above is
        # reassigned (not mutated in place) after ``super().__init__``, so setting
        # the cache any earlier would bind it to a stale, near-empty grammar.
        if self.default_cache_type == CacheType.HDF5:
            self.set_cache(
                cache_type=Discipline.CacheType.HDF5,
                hdf_file_path=self._cache_file_path,
                hdf_node_path="node",
            )

        # Set status to DONE, to avoid being locked in FAILED mode.
        self._chain._status = ExecutionStatus.Status.DONE
        for disc in self._chain.disciplines:
            disc._status = ExecutionStatus.Status.DONE

        # Set cache of internal disciplines to None, such that the model cache
        # can be deactivated simply with ``model.cache = None``.
        self._chain.cache = None
        for disc in self._chain.disciplines:
            disc.cache = None

        self._component_with_jacobian = self._chain.disciplines[0]
        # TODO check if integration of jacobian is correct
        self._set_differentiated_names(self._chain.disciplines[0])

        if isinstance(self._chain.disciplines[0].input_grammar, JSONGrammar):
            self.lower_bounds, self.upper_bounds, self.input_space = load_input_bounds(
                self._chain.disciplines[0].input_grammar
            )
        else:
            self.input_space = {}
            self.lower_bounds = {}
            self.upper_bounds = {}
            for name in self._chain.disciplines[0].input_grammar.names:
                self.lower_bounds[name] = [-inf]
                self.upper_bounds[name] = [inf]
                self.input_space[name] = [-inf, inf]

        if self.__material is not None:
            for component in self._chain.disciplines:
                if isinstance(component.input_grammar, JSONGrammar):
                    check_material_bounds(self.__material, component.input_grammar)

        # Set status to DONE, to avoid being locked in FAILED mode.
        self.execution_status.value = ExecutionStatus.Status.DONE

        # Reset execution time, otherwise the execution is cumulated over all the
        # executions of the model instance.
        self._chain.exec_time = 0.0

    def __get_solver_version(self) -> str:
        """Return the version of the solver of the model, empty if it is unknown."""
        from vimseo.config.global_configuration import _configuration as config

        solver = config.solvers.get(self.SOLVER)
        if solver is None:
            LOGGER.warning(
                "The solver %s of the model %s is not in the configuration, whose "
                "solvers are %s: its version is unknown.",
                self.SOLVER,
                self.name,
                sorted(config.solvers),
            )
            return ""
        return str(solver.version)

    def _get_constructor_arguments(self) -> dict[str, Any]:
        """Return the arguments which can be named in ``CONSTRUCTOR_INPUT_NAMES``."""
        return pop_constructor_arguments(self)

    def __create_context_input_data(self) -> dict[str, ndarray]:
        """Create the values of the context inputs, see :mod:`.context_inputs`.

        Raises:
            TypeError: If the value of an argument of the constructor cannot be an
                input.
            ValueError: If a component already has an input with the same name, or a
                name is not the one of an argument of the constructor.
        """
        data = {}
        for name, attribute_name, value in (
            (ContextInputNames.model_version, "VERSION", self.VERSION),
            (ContextInputNames.solver, "SOLVER", self.SOLVER),
            (
                ContextInputNames.solver_version,
                "SOLVER",
                self.__get_solver_version() if self.SOLVER else "",
            ),
        ):
            if not value:
                continue
            if name.value in self.input_grammar:
                msg = (
                    f"The model {self.name} declares a {attribute_name}, but its "
                    f"components already have an input named '{name.value}'."
                )
                raise ValueError(msg)
            data[name.value] = array([value])

        arguments = self._get_constructor_arguments()
        for name in self.CONSTRUCTOR_INPUT_NAMES:
            prefix = f"The constructor input '{name}' of the model {self.name}"
            if name in self.input_grammar or name in data:
                msg = f"{prefix} is already an input of the model."
                raise ValueError(msg)
            if name not in arguments:
                msg = (
                    f"{prefix} is not an argument of its constructor. Name it in the "
                    f"signature of the constructor, or in the options of the discipline."
                )
                raise ValueError(msg)
            try:
                data[name] = to_input_value(arguments[name])
            except TypeError as error:
                msg = (
                    f"{prefix} cannot be an input: {error}. Its value is "
                    f"{arguments[name]!r}; it must be a number, a string, a boolean, a "
                    f"path, a sequence of them or a dictionary."
                )
                raise TypeError(msg) from error
        return data

    def __check_context_inputs(self, input_data: StrKeyMapping) -> None:
        """Check that the context inputs have the values set by the model.

        Args:
            input_data: The input data passed to the model, completed by its default
                input data.

        Raises:
            RuntimeError: If a context input has another value. It is not a
                ``ValueError``, since a GEMSEO DOE skips the samples raising it.
        """
        for name, value in self._context_input_data.items():
            # The name of the input in a process with namespaces, e.g. a calibration.
            name = self.input_grammar.to_namespaced.get(name, name)
            passed_value = input_data.get(name, self.default_input_data.get(name))
            if not is_same_value(value, passed_value):
                msg = (
                    f"The input '{name}' of the model {self.name} is read-only: its "
                    f"value is {value.tolist()}, not {passed_value!r}. It tells which model "
                    f"computes the results: create another model to change it."
                )
                raise RuntimeError(msg)

    def _set_differentiated_names(self, component_with_jacobian):
        self._differentiated_input_names = (
            component_with_jacobian._differentiated_input_names
        )
        self._differentiated_output_names = (
            component_with_jacobian._differentiated_output_names
        )

    @property
    def description(self):
        """The model description."""
        default_inputs_by_group = {}
        for group_name, group_values in self._classify_variables(
            self.default_input_data
        ).items():
            default_inputs_by_group[group_name] = {
                name: value.tolist() for name, value in group_values.items()
            }
        return ModelDescription(
            self.name,
            self.SUMMARY,
            self.load_case,
            self.get_dataflow(),
            default_inputs_by_group,
            version=self.VERSION,
        )

    @property
    def image_path(self) -> Path | None:
        """The fully-qualified path to the image illustrating the model.

        If no image is associated to the model, the path to the image associated with the
        load case is returned.
        """
        try:
            image_paths = self.auto_get_file(".png", [self._load_case.name])
            if len(image_paths) > 1:
                LOGGER.warning(
                    f"There are more than one image associated with"
                    f" model {self.__class__.__name__}"
                    f" and load case {self._load_case.name}."
                    f" Only the first one is shown."
                )
            return image_paths[0]
        except FileNotFoundError:
            return self._load_case.image_path

    def show_image(self) -> None:
        """Show the image illustrating the load case."""
        if self.image_path:
            imshow(asarray(imread(self.image_path)))

    @property
    def numerical_variable_names(self):
        """The input variable names which are numerical parameters."""
        return copy(self.NUMERICAL_VARIABLE_NAMES)

    @property
    def boundary_condition_variable_names(self):
        """The input variable names which are boundary condition parameters."""
        return copy(self.load_case.bc_variable_names)

    @property
    def material_variable_names(self):
        """The input variable names which are material parameters."""
        return (
            list(self.__material.get_values_as_dict().keys()) if self.__material else []
        )

    @property
    def context_variable_names(self) -> list[str]:
        """The names of the read-only input variables which tell what the model is.

        See :mod:`.context_inputs`.
        """
        return list(self._context_input_data)

    @property
    def geometrical_variable_names(self):
        """The input variable names which are geometrical parameters."""
        return copy([
            name
            for name in self.input_grammar.names
            if name
            not in (
                self.material_variable_names
                + self.numerical_variable_names
                + self.boundary_condition_variable_names
                + self.context_variable_names
            )
        ])

    def __str__(self):
        return str(self.description)

    def get_dataflow(self):
        """The inputs and outputs of the components of the model.

        Returns:
             A dictionary mapping component name to its input and output names.
        """

        dataflow = {
            "model_inputs": self.get_input_data_names(),
            "model_outputs": self.get_output_data_names(),
        }

        for component in self._chain.disciplines:
            dataflow[component.name] = {
                "inputs": list(component.input_grammar.names),
                "outputs": list(component.output_grammar.names),
            }

        return dataflow

    def execute(
        self,
        input_data: StrKeyMapping = READ_ONLY_EMPTY_DICT,
    ) -> DisciplineData:
        self.__check_context_inputs(input_data)
        output_data = super().execute(input_data)
        # Done here and not in ``_run``, which is skipped when the outputs are
        # retrieved from the cache: the simulation is used by the analysis node all the same.
        record_simulation_from_outputs(output_data)
        return output_data

    def _can_load_cache(self, input_data: StrKeyMapping) -> bool:
        # Overridden to detect a cache written by an older version of the model,
        # whose outputs do not match the output grammar any more
        # (e.g. after an output or a metadata is renamed):
        # such a cache is backed up and cleared, and the model is executed.
        try:
            cache_entry = self.cache[input_data]
        except KeyError:
            # An output of the cached entry is not in the output grammar any more.
            cache_entry = None
        else:
            if not cache_entry.outputs:
                return False

        if (
            cache_entry is None
            or not self.output_grammar.required_names <= cache_entry.outputs.keys()
        ):
            self.__discard_stale_cache()
            return False

        self._set_data_from_cache(cache_entry)
        return True

    def __discard_stale_cache(self) -> None:
        """Back up the cache file and clear the cache."""
        message = (
            f"The cache of {self.name} holds outputs that do not match "
            "its output grammar, e.g. written by an older version of the model"
        )
        cache_file_path = Path(self._cache_file_path)
        if isinstance(self.cache, HDF5Cache) and cache_file_path.is_file():
            # A copy rather than a move, since the file may be held open.
            backup_path = cache_file_path.with_name(
                f"{cache_file_path.stem}.stale-"
                f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}{cache_file_path.suffix}"
            )
            copy2(cache_file_path, backup_path)
            message += f"; it is backed up to {backup_path}"

        LOGGER.warning("%s, then cleared.", message)
        self.cache.clear()

    def _run(self, input_data):
        start_time = time()

        # A new identifier for each simulation really run (not the cached ones).
        self._run_id = new_run_id()
        analysis_node_run = current_analysis_node_run()
        self._analysis_node_run_id = (
            "" if analysis_node_run is None else analysis_node_run.analysis_node_run_id
        )

        if self._whether_use_scratch_dir():
            self._scratch_manager.create_job_directory()
            LOGGER.info(
                f"Current scratch directory is {self._scratch_manager._job_directory}."
            )

        self._archive_manager.create_job_directory(
            self._run_id,
            input_data,
            {
                MetaDataNames.model: self.__class__.__name__,
                MetaDataNames.load_case: self._load_case.name,
                MetaDataNames.job_name: self._job_name,
                MetaDataNames.date: datetime.today().isoformat(" "),
                MetaDataNames.run_id: self._run_id,
                MetaDataNames.analysis_node_run_id: self._analysis_node_run_id,
                MetaDataNames.study_name: self._archive_manager.study_name,
            },
        )
        LOGGER.info(
            f"Current archive directory is {self._archive_manager._job_directory}."
        )

        # The commands use the version which is an input of the model, and not the one of
        # the configuration, which may have changed since the creation of the model.
        solver_version = self._context_input_data.get(ContextInputNames.solver_version)
        solver_version = "" if solver_version is None else str(solver_version[0])
        for discipline in self._chain.disciplines:
            discipline._job_directory = self._scratch_manager.job_directory
            job_executor = getattr(discipline, "job_executor", None)
            if job_executor is not None:
                job_executor.solver_version = solver_version

        try:
            self._chain.execute(input_data)
            output_data = self._chain.get_output_data()

            end_time = time()
            self._run_time = end_time - start_time

            # Collect field files, generate metadata and write the archive (results
            # + persistent files); then enforce the scratch-persistency policy.
            self.archive_outputs(output_data)
        except BaseException:
            self._archive_manager.abort_job()
            raise
        self._manage_persistency(output_data)

        return output_data

    def _compute_jacobian(
        self,
        input_names: Iterable[str] = (),
        output_names: Iterable[str] = (),
    ) -> None:
        # TODO check if integration of jacobian is correct
        self._init_jacobian(
            input_names=self._differentiated_input_names,
            output_names=self._differentiated_output_names,
        )
        self.jac = self._component_with_jacobian.linearize(
            self.get_input_data(), execute=False
        )

    @property
    def n_cpus(self) -> int:
        """The number of CPUs to run this model.

        It is the ``n_cpus`` option of the job executor of the :attr:`run` component,
        or 1 when this component has no job executor.
        """
        job_executor = self.job_executor
        if job_executor is None:
            return 1
        return job_executor.options.get("n_cpus", 1)

    @staticmethod
    def get_metadata_names():
        return [k.name for k in MetaDataNames]

    def get_output_data_names(self, remove_metadata: bool = False) -> list[str]:
        """

        Args:
            remove_metadata: Whether to remove the metadata from the output data names.

        """
        output_data_names = list(self.output_grammar.names)

        if remove_metadata:
            for name in self.get_metadata_names():
                if name in output_data_names:
                    output_data_names.remove(name)

        return output_data_names

    @property
    def load_case(self) -> LoadCase:
        """The load case."""
        return self._load_case

    @property
    def material(self) -> Material:
        """The material."""
        return self.__material

    @property
    def plots(self) -> list[Plot]:
        """The definitions of the figures, from the model, overridden or completed by
        the load case.

        A load-case ``PLOTS`` entry whose abscissa and first ordinate match a model
        ``PLOTS`` entry replaces it (keeping the model's position in the list); any
        other load-case entry is added as an extra, load-case-specific figure. See
        :func:`.merge_plots`.
        """
        return merge_plots(self.PLOTS, self._load_case.PLOTS)

    def _plot_curves(self, figures, result, directory_path, save, show, prefix=""):
        for curve_set in result.plots:
            spec = curve_set.spec
            file_name = f"{prefix}{spec.get_file_name()}"
            figures[spec.get_name()] = superpose_curves(
                curve_set,
                directory_path=directory_path,
                file_name=file_name,
                save=save,
                show=show,
            )
            LOGGER.info(f"Plot {file_name} is saved in {Path(directory_path)}")
        return figures

    def plot_results(
        self,
        directory_path: str | Path = "",
        save: bool = True,
        show: bool = False,
        scalar_names: Iterable[str] = (),
        data: str = "PLOTS",
    ) -> Mapping[str, Figure]:
        """Plots the results, from the definition of the figures in the PLOTS variable.

        Args:
            directory_path: A path where to save the plots, in files prefixed by the
                names of the model and of the load case. If empty, the job directory
                of the simulation in the archive, where the files are not prefixed
                (the path already names the model and the load case), else the
                current working directory.
            save: Whether to save the plot.
            show: Whether to show the plot.
            scalar_names: The scalars to plot in a scatter matrix. Show all scalars by default.
            data: Either ``"PLOTS"`` to draw the figures defined in ``PLOTS``,
                or ``"SCALARS"`` to draw a scatter matrix of the scalar outputs.

        Returns:
            The figures, indexed by their name.
        """
        # The job directory already names the model and the load case: a prefix
        # would only lengthen paths, which are limited to 260 characters on Windows.
        prefix = (
            f"{self.name}_{self._load_case.name}_"
            if directory_path != "" or not self.archive_manager.job_directory
            else ""
        )
        if save:
            directory_path = (
                Path(directory_path)
                if directory_path != ""
                else Path(self.archive_manager.job_directory or Path.cwd())
            )
            if not directory_path.exists():
                directory_path.mkdir(parents=True)
            LOGGER.info(f"Saving plots to {directory_path.absolute()}")
        else:
            directory_path = ""

        from vimseo.core.model_result import ModelResult

        result = ModelResult.from_dict(
            {"inputs": self.get_input_data(), "outputs": self.get_output_data()},
            model=self,
        )
        figures = {}
        if data == "PLOTS":
            figures = self._plot_curves(
                figures, result, directory_path, save, show, prefix
            )
        elif data == "SCALARS":
            plot = ScatterMatrix(
                Dataset.from_dataframe(
                    DataFrame.from_dict([result.scalars(variable_names=scalar_names)])
                )
            )
            figures["scalars"] = plot.execute(
                directory_path=directory_path,
                file_name="scalars.html",
                save=save,
                show=show,
            )
        else:
            msg = f"Unknown data type {data} for plotting."
            raise ValueError(msg)

        return figures

    def auto_get_file(
        self,
        file_suffix: str,
        load_cases: Iterable[str] = (),
    ) -> Iterable[Path]:
        """Return file paths for files following a naming convention and placed next to
        the model class or its parents, or next to a model load case class. Naming
        convention is {model_class_name}{file_suffix} or
        {model_class_name}_{load_case}{file_suffix}.

        Args:
            file_suffix: The suffix, including the extension, of the file to be searched
                in next to model class or its parents.
            load_cases: an iterable of load cases. If specified, only the files placed
                next to these load case classes are searched.
                Otherwise, all load case classes associated to the model are considered.

        Returns:
            A list of file paths.
        """
        from vimseo.api import get_available_load_cases

        cls = self.__class__
        model_name = cls.__name__
        load_cases = load_cases or get_available_load_cases(model_name)
        classes = [cls] + [
            base for base in cls.__bases__ if issubclass(base, Discipline)
        ]
        names = [model_name] + [cls.__name__ for cls in classes[1:]]

        matching_files = []
        for cls, name in zip(classes, names, strict=False):
            class_module = sys.modules[cls.__module__]
            directory_path = Path(class_module.__file__).parent.absolute()
            file_path = directory_path / f"{name}{file_suffix}"
            if file_path.is_file():
                matching_files.append(file_path)
            for load_case in load_cases:
                file_path = directory_path / f"{name}_{load_case}{file_suffix}"
                if file_path.is_file():
                    matching_files.append(file_path)

        if not matching_files:
            msg = (
                f"No files with suffix {file_suffix} were found next "
                f"to the model {self.name} or its parent class."
            )
            raise FileNotFoundError(msg)

        return matching_files

    @property
    def scratch_job_directory(self) -> Path | str:
        """The Path to the scratch job directory, once the model is executed.

        Before model execution, or if the model uses the cache, the empty string is
        returned.
        """

        return self._scratch_manager.job_directory

    @property
    def run(self) -> BaseComponent:
        """The component running the external software.

        It is the component whose ``is_run_component`` is ``True``, e.g. the
        run-processor of a :class:`.PreRunPostModel`, else the first component.

        Raises:
            ValueError: When several components are run components.
        """
        components = self._chain.disciplines
        run_components = [
            component
            for component in components
            if getattr(component, "is_run_component", False)
        ]
        if len(run_components) > 1:
            names = ", ".join(component.name for component in run_components)
            msg = f"The model {self.name} has several run components: {names}."
            raise ValueError(msg)
        return run_components[0] if run_components else components[0]

    def set_n_cpus(self, n_cpus: int) -> None:
        """Set the number of CPUs used to run the external software of the model.

        It sets the ``n_cpus`` option of the job executor of the :attr:`run`
        component, keeping its other options.

        Args:
            n_cpus: The number of CPUs.

        Raises:
            ValueError: When the run component has no job executor.
        """
        job_executor = self.job_executor
        if job_executor is None:
            msg = (
                f"The number of CPUs of the model {self.name} cannot be set: its run "
                f"component {self.run.name} has no job executor."
            )
            raise ValueError(msg)
        job_executor.update_options(n_cpus=n_cpus)

    @property
    def job_executor(self):
        """The job executor the job-settings form configures and the run step restores.

        The executor of the model's :attr:`run` component — the scheduler doing
        the heavy solve — or ``None`` when that component carries none. It never
        raises: a model whose pre/post run interactively while its run uses a
        scheduler carries several distinct executors, which is legitimate.
        """
        return getattr(self.run, "job_executor", None)

    def _classify_variables(self, data):
        """Split a dictionary of variables according to the variable groups:
         geometrical, material,
         boundary conditions and numerical variables.

        Args:
            data: a dictionary mapping variable names to their value.

        Return:
            ``data`` splitted according to the variable groups.
        """
        return {
            self.InputGroupNames.NUMERICAL_VARS: {
                name: value
                for name, value in data.items()
                if name in self.numerical_variable_names
            },
            self.InputGroupNames.BC_VARS: {
                name: value
                for name, value in data.items()
                if name in self.boundary_condition_variable_names
            },
            self.InputGroupNames.GEOMETRICAL_VARS: {
                name: value
                for name, value in data.items()
                if name in self.geometrical_variable_names
            },
            self.InputGroupNames.MATERIAL_VARS: {
                name: value
                for name, value in data.items()
                if name in self.material_variable_names
            },
        }

    def generate_metadata(self, output_data_raw) -> MetaData:

        if self._chain.execution_status.value != ExecutionStatus.Status.DONE:
            error = 1
        else:
            error = output_data_raw.get(
                MetaDataNames.error_code, self._ERROR_CODE_DEFAULT
            )

        vims_git_version = _get_vimseo_version()
        user = get_user_name()
        return MetaData(**{
            MetaDataNames.model: array([self.__class__.__name__]),
            MetaDataNames.load_case: array([self._load_case.name]),
            # ``error`` may be a scalar (default / failure) or a 1-element array
            MetaDataNames.error_code: np.atleast_1d(error).astype(int),
            MetaDataNames.description: array([str(self.job_description)]),
            MetaDataNames.job_name: array([self._job_name]),
            # Use a non-empty list in the absence of persistent files, otherwise
            # this variable is not stored in the cache.
            MetaDataNames.persistent_result_files: (
                array([""])
                if len(self._archive_manager.persistent_file_names) == 0
                else array(self._archive_manager.persistent_file_names)
            ),
            MetaDataNames.n_cpus: array([
                self.n_cpus if hasattr(self, "n_cpus") else 0
            ]),
            MetaDataNames.date: array([datetime.today().isoformat(" ")]),
            MetaDataNames.cpu_time: array([self._run_time]),
            MetaDataNames.user: array([user]),
            MetaDataNames.machine: array([str(socket.gethostname())]),
            MetaDataNames.vims_git_version: array([vims_git_version]),
            MetaDataNames.directory_archive_root: array([
                str(self._archive_manager._root_directory.resolve())
            ]),
            MetaDataNames.directory_archive_job: array([
                str(self._archive_manager.job_directory)
            ]),
            MetaDataNames.directory_scratch_root: array([
                str(self._scratch_manager._root_directory.resolve())
            ]),
            MetaDataNames.directory_scratch_job: array([
                str(self._scratch_manager.job_directory)
            ]),
            MetaDataNames.run_id: array([self._run_id]),
            MetaDataNames.analysis_node_run_id: array([self._analysis_node_run_id]),
            MetaDataNames.study_name: array([self._archive_manager.study_name]),
            MetaDataNames.status: array([run_kind.FINISHED]),
        })

    def create_cache_from_archive(
        self, run_ids: Iterable[str] | None = None
    ) -> HDF5Cache:
        """Defines a temporary HDF5 cache file, based on results found on the current
        archive.

        Args:
            run_ids: The IDs of the runs to put in the cache.
                If ``None``, use all the runs of the current archive or experiment.
                If empty, the cache is empty.
        """

        # cache file preparation
        cache_dir_path = Path(self._cache_file_path).parent
        self._cache_file_path = Path(
            cache_dir_path
            / f"{self.__class__.__name__}_{self._load_case.name}_from_archive.hdf"
        )
        self._cache_file_path.unlink(
            missing_ok=True
        )  # delete possible old tmp cache file
        # note that tolerance is important for now: see issue #233.

        self.set_cache(
            cache_type=Discipline.CacheType.HDF5,
            hdf_file_path=self._cache_file_path,
            hdf_node_path="node",
            tolerance=1.0e-10,
        )

        results = self._archive_manager.get_archived_results(run_ids=run_ids)
        if results is None:
            return None

        for result in results:
            if not isinstance(self.cache, SimpleCache):
                to_array = self.output_grammar.data_converter.convert_value_to_array
                for name, value in result["outputs"].items():
                    result["outputs"][name] = to_array(name, value)

            self.cache.cache_outputs(result["inputs"], result["outputs"])
            # jacobian = None
            #
            # # append a cache entry with the current result
            # self.cache[result["inputs"]] = (result["outputs"], jacobian)

        return self.cache

    def _collect_field_files(self, output_data):
        """Register the run's field files as persistent and add them to *output_data*.

        Scans the scratch job directory for files matching ``FIELDS_FROM_FILE``,
        records them on the archive manager (so :meth:`archive_outputs` copies
        them), and adds their names into *output_data* as the field outputs.
        """
        field_file_names = defaultdict(list)
        if self.scratch_job_directory not in ["", None]:
            for f in self.scratch_job_directory.iterdir():
                for name, field_re in self.FIELDS_FROM_FILE.items():
                    if match(field_re, f.name):
                        field_file_names[name].append(f.name)

        if set(field_file_names.keys()) != set(self.FIELDS_FROM_FILE.keys()):
            missing_fields = set(self.FIELDS_FROM_FILE.keys()) - set(
                field_file_names.keys()
            )
            LOGGER.warning(
                f"The following fields have not been found in the scratch job directory: "
                f"{missing_fields}."
            )

        self._archive_manager.add_persistent_file_names([
            file_name
            for file_names in field_file_names.values()
            for file_name in file_names
        ])

        output_data.update({
            name: array([str(file_name) for file_name in field_file_names[name]])
            for name in field_file_names
        })

    def archive_outputs(self, output_data):
        """Archive the model result: field files, metadata, results, persistent files.

        Runs the archive half of the ``execute`` tail against the current scratch
        job directory — collecting field files (:meth:`_collect_field_files`),
        generating the metadata into *output_data*, then writing ``results.json``
        and copying the persistent files through the archive manager. The archive
        job directory must already be created
        (``self._archive_manager.create_job_directory()``). Unlike
        :meth:`_manage_persistency` it does **not** touch the scratch-persistency
        policy, so a caller that ran individual disciplines (the vtt GUI's
        pre/run/post flow) can archive exactly as ``model.execute`` does without
        deleting the job directory it is reading.
        """
        self._collect_field_files(output_data)

        meta_data = self.generate_metadata(output_data)
        output_data.update(asdict(meta_data))

        result_model = {"inputs": self.get_input_data(), "outputs": output_data}
        self._archive_manager.enforce_persistency_policy(result_model)
        self._archive_manager.copy_persistent_files(self._scratch_manager.job_directory)
        return output_data

    def _manage_persistency(self, output_data):
        """Enforce the scratch-persistency policy (archiving is done separately)."""
        result_model = {"inputs": self.get_input_data(), "outputs": output_data}
        self._scratch_manager.enforce_persistency_policy(result_model)

    def _whether_use_scratch_dir(self):
        return any(d.USE_JOB_DIRECTORY for d in self._chain.disciplines)

    @property
    def archive_manager(self):
        """The archive manager."""
        return self._archive_manager

    def set_cache(
        self,
        cache_type: CacheType,
        tolerance: float = 0.0,
        **kwargs: Any,
    ) -> None:
        if cache_type != CacheType.HDF5:
            super().set_cache(cache_type, tolerance=tolerance, **kwargs)
            return
        kwargs.setdefault("hdf_node_path", self.name)
        self.cache = ModelCache(
            tolerance=tolerance,
            input_data_converter=self.input_grammar.data_converter,
            output_data_converter=self.output_grammar.data_converter,
            **kwargs,
        )

    def reset_cache(self, new_cache_path: str | Path):
        """Create a new cache with another file path.

        Has an effect only for ``HDF5`` cache.
        """
        self._cache_file_path = new_cache_path
        self.set_cache(
            cache_type=CacheType.HDF5,
            hdf_file_path=self._cache_file_path,
            hdf_node_path="node",
        )
