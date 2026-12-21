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

# Copyright (c) 2022 IRT-AESE.
# All rights reserved.
#
# Contributors:
#    INITIAL AUTHORS -
#        :author: Jorge CAMACHO-CASERO, Ludovic BARRIERE
#    OTHER AUTHORS   - MACROSCOPIC CHANGES
from __future__ import annotations

import logging
from collections import defaultdict
from typing import TYPE_CHECKING
from typing import Any

from gemseo.algos.design_space import DesignSpace
from gemseo.datasets.io_dataset import IODataset
from gemseo.scenarios.doe_scenario import DOEScenario
from gemseo.utils.directory_creator import DirectoryNamingMethod
from numpy import allclose
from numpy import argsort
from numpy import array
from numpy import asarray
from numpy import atleast_1d
from numpy import hstack
from numpy import tile
from pandas import concat
from pydantic import Field

from vimseo.analysis_nodes.base_analysis_node import BaseAnalysisNode
from vimseo.analysis_nodes.base_composite_analysis_node import BaseCompositeAnalysisNode
from vimseo.analysis_nodes.base_settings import BaseInputs
from vimseo.analysis_nodes.base_settings import BaseSettings
from vimseo.analysis_nodes.doe.doe import _set_output_names
from vimseo.analysis_nodes.doe.doe_result import DOEResult
from vimseo.config.global_configuration import _configuration as config
from vimseo.core.base_integrated_model import IntegratedModel
from vimseo.utilities.datasets import DatasetInput
from vimseo.utilities.datasets import resolve_io_groups

if TYPE_CHECKING:
    from collections.abc import Mapping
    from collections.abc import Sequence
    from pathlib import Path

    from gemseo.datasets.dataset import Dataset
    from numpy import ndarray

LOGGER = logging.getLogger(__name__)


def _is_numeric(values: ndarray, default_value: Any) -> bool:
    """Return whether the samples of an input can be sampled in a design space.

    Args:
        values: The samples of the input.
        default_value: The default value of the input in the model, if any.
    """
    if default_value is not None and asarray(default_value).dtype.kind == "U":
        return False
    try:
        values.astype(float)
    except (TypeError, ValueError):
        return False
    return True


def _is_default_value(values: ndarray, default_value: Any) -> bool:
    """Return whether all the samples of an input are its default value.

    Args:
        values: The samples of the input, shaped as ``(n_samples, size)``.
        default_value: The default value of the input in the model.
    """
    default_value = atleast_1d(default_value).ravel()
    return values.shape[1] == default_value.size and bool(
        (values == default_value).all()
    )


class CustomDOESettings(BaseSettings):
    input_names: list[str] = Field(
        default=[],
        description="The names of the variables defining the input variables on which "
        "the DOE is executed. If left to default value, all variable in group "
        "``IODataset.INPUT_GROUP`` of ``input_dataset`` are considered. The model uses "
        "its default values for the other inputs, even if ``input_dataset`` has them.",
    )
    output_names: list[str] = Field(
        default=[],
        description="The names of the variables computed by the model. If left to "
        "default value, all output variables of the model are considered.",
    )


class CustomDOEInputs(BaseInputs):
    model: IntegratedModel | None = None
    input_dataset: DatasetInput | None = Field(
        default=None,
        description="The samples on which the model is run, either as a mapping of "
        "input names to values, a DataFrame or a dataset. When the data does not "
        "declare an input group, the input variables of the model are used. The values "
        "can be strings: a DOE is then run for each combination of these values.",
    )


class CustomDOEAnalysisNode(BaseCompositeAnalysisNode):
    """Run a Custom DOE executing an :class:`~.IntegratedModel` over a
    :class:`~.gemseo.algos.parameter_space.ParameterSpace`."""

    results: DOEResult
    """The results of a :class:`~.CustomDOEAnalysisNode`."""

    _INPUTS = CustomDOEInputs

    _SETTINGS = CustomDOESettings

    def __init__(
        self,
        root_directory: str | Path = config.root_directory,
        directory_naming_method: DirectoryNamingMethod = DirectoryNamingMethod.NUMBERED,
        working_directory: str | Path = config.working_directory,
        **options,
    ):
        super().__init__(
            root_directory=root_directory,
            directory_naming_method=directory_naming_method,
            working_directory=working_directory,
            **options,
        )
        self.result = DOEResult()

    @BaseAnalysisNode._validate
    def execute(
        self,
        inputs: CustomDOEInputs | None = None,
        settings: CustomDOESettings | None = None,
        **options,
    ) -> DOEResult:
        model = options["model"]
        self.result.metadata.model = getattr(model, "description", None)
        # The figures of the model, for the visualization of the result.
        self.result.plots = list(getattr(model, "plots", []))
        input_dataset = resolve_io_groups(
            options["input_dataset"], model=model, input_names=options["input_names"]
        )
        load_case = model.load_case.name
        doe_name = f"DOE_{model.name}_{load_case}_CustomDOE"

        input_names = (
            input_dataset.get_variable_names(group_name=IODataset.INPUT_GROUP)
            if len(options["input_names"]) == 0
            else options["input_names"]
        )
        if not set(input_names).issubset(set(model.get_input_data_names())):
            LOGGER.warning(
                "Some of the specified input names are not "
                f"input variables of the model: {set(input_names) - set(model.get_input_data_names())}. "
            )
            input_names = [
                name for name in input_names if name in model.get_input_data_names()
            ]

        self.__warn_about_ignored_samples(model, input_dataset, input_names)

        output_names = _set_output_names(model, options["output_names"])
        samples = {
            name: input_dataset.get_view(variable_names=name).to_numpy()
            for name in input_names
        }
        if all(
            _is_numeric(values, model.default_input_data.get(name))
            for name, values in samples.items()
        ):
            self.result.dataset = self.__evaluate(
                model, samples, output_names, doe_name
            )
        else:
            self.result.dataset = self.__evaluate_by_group(
                model, samples, output_names, doe_name
            )
        return self.result

    @staticmethod
    def __warn_about_ignored_samples(
        model: IntegratedModel, input_dataset: Dataset, input_names: Sequence[str]
    ) -> None:
        """Warn when the dataset holds samples that the model does not use.

        Args:
            model: The model.
            input_dataset: The dataset of the samples.
            input_names: The names of the inputs of the DOE.
        """
        ignored_names = [
            name
            for name in input_dataset.variable_names
            if name not in input_names
            and name in model.get_input_data_names()
            and name in model.default_input_data
            and not _is_default_value(
                input_dataset.get_view(variable_names=name).to_numpy(),
                model.default_input_data[name],
            )
        ]
        if ignored_names:
            LOGGER.warning(
                "The samples of %s are ignored because these inputs are not in the "
                "``input_names`` of the DOE: the model uses its default values, which "
                "are different.",
                ignored_names,
            )

    @staticmethod
    def __evaluate(
        model: IntegratedModel,
        samples: Mapping[str, ndarray],
        output_names: Sequence[str],
        doe_name: str,
    ) -> IODataset:
        """Evaluate the model on numerical samples.

        Args:
            model: The model.
            samples: The samples of the inputs, shaped as ``(n_samples, size)``.
            output_names: The names of the outputs.
            doe_name: The name of the DOE.

        Returns:
            The inputs and outputs, without the samples whose evaluation failed.
        """
        design_space = DesignSpace()
        for name, values in samples.items():
            design_space.add_variable(name, size=values.shape[1])

        scenario = DOEScenario(
            [model],
            output_names[0],
            design_space,
            formulation_name="DisciplinaryOpt",
        )
        if len(output_names) > 1:
            for name in output_names[1:]:
                scenario.add_observable(name)

        scenario.execute(algo_name="CustomDOE", samples=hstack(list(samples.values())))
        return scenario.to_dataset(name=doe_name, opt_naming=False)

    def __evaluate_by_group(
        self,
        model: IntegratedModel,
        samples: Mapping[str, ndarray],
        output_names: Sequence[str],
        doe_name: str,
    ) -> IODataset:
        """Evaluate the model on samples holding values which are not numbers.

        A design space only holds numbers. So the samples are grouped by combination of
        the other values, which are the default values of the model while the numerical
        samples of the group are evaluated.

        Args:
            model: The model.
            samples: The samples of the inputs, shaped as ``(n_samples, size)``.
            output_names: The names of the outputs.
            doe_name: The name of the DOE.

        Returns:
            The inputs and outputs in the order of the samples, without the samples
            whose evaluation failed.
        """
        numeric_samples = {
            name: values.astype(float)
            for name, values in samples.items()
            if _is_numeric(values, model.default_input_data.get(name))
        }
        other_names = [name for name in samples if name not in numeric_samples]
        if not numeric_samples:
            numeric_samples = self.__get_constant_samples(
                model, len(samples[other_names[0]])
            )

        combinations_to_indices = defaultdict(list)
        for index, combination in enumerate(
            zip(*(map(tuple, samples[name]) for name in other_names), strict=True)
        ):
            combinations_to_indices[combination].append(index)

        default_input_data = dict(model.default_input_data)
        indices = []
        datasets = []
        try:
            for combination, group_indices in combinations_to_indices.items():
                model.default_input_data.update({
                    name: array(value)
                    for name, value in zip(other_names, combination, strict=True)
                })
                group_samples = {
                    name: values[group_indices]
                    for name, values in numeric_samples.items()
                }
                dataset = self.__evaluate(model, group_samples, output_names, doe_name)
                indices.extend(
                    group_indices[position]
                    for position in self.__find_evaluated_samples(
                        dataset, group_samples
                    )
                )
                datasets.append(dataset)
        finally:
            model.default_input_data = default_input_data

        evaluations = concat(datasets, ignore_index=True)
        evaluations = evaluations.iloc[argsort(indices)].reset_index(drop=True)
        indices = sorted(indices)

        dataset = IODataset(dataset_name=doe_name)
        for name, values in samples.items():
            dataset.add_input_variable(name, values[indices])
        outputs = evaluations[[IODataset.OUTPUT_GROUP]]
        return IODataset(concat([dataset, outputs], axis=1), dataset_name=doe_name)

    @staticmethod
    def __get_constant_samples(
        model: IntegratedModel, n_samples: int
    ) -> dict[str, ndarray]:
        """Return samples of a numerical input of the model equal to its default value.

        They give a variable to the design space when no input of the DOE is numerical.

        Args:
            model: The model.
            n_samples: The number of samples.

        Raises:
            ValueError: If the model has no numerical input.
        """
        for name, value in model.default_input_data.items():
            value = atleast_1d(value)
            if value.ndim == 1 and value.dtype.kind in "if":
                return {name: tile(value.astype(float), (n_samples, 1))}
        msg = f"The model {model.name} has no numerical input: it cannot run a DOE."
        raise ValueError(msg)

    @staticmethod
    def __find_evaluated_samples(
        dataset: IODataset, samples: Mapping[str, ndarray]
    ) -> list[int]:
        """Return the positions of the samples that were evaluated without error.

        Args:
            dataset: The inputs and outputs of the evaluated samples, in the order of
                the samples.
            samples: The samples, including the ones whose evaluation failed.
        """
        evaluated_values = dataset.get_view(variable_names=list(samples)).to_numpy()
        values = hstack(list(samples.values()))
        if len(evaluated_values) == len(values):
            return list(range(len(values)))
        positions = []
        for position, value in enumerate(values):
            if len(positions) < len(evaluated_values) and allclose(
                evaluated_values[len(positions)].astype(float), value
            ):
                positions.append(position)
        return positions
