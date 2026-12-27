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
from typing import TYPE_CHECKING
from typing import Any

from gemseo.algos.parameter_space import ParameterSpace
from gemseo.datasets.dataset import Dataset
from gemseo.uncertainty import create_sensitivity_analysis
from gemseo.utils.directory_creator import DirectoryNamingMethod
from numpy import where
from pydantic import Field
from pydantic import NonNegativeInt
from pydantic import TypeAdapter

from vimseo.analysis_nodes.base_composite_analysis_node import BaseCompositeAnalysisNode
from vimseo.analysis_nodes.base_settings import BaseInputs
from vimseo.analysis_nodes.base_settings import BaseSettings
from vimseo.analysis_nodes.doe.doe import DOEAnalysisNode
from vimseo.analysis_nodes.doe.doe_result import DOEResult
from vimseo.analysis_nodes.sensitivity.doe_samples import UNSTRUCTURED_ALGO
from vimseo.analysis_nodes.sensitivity.doe_samples import check_no_nan_output
from vimseo.analysis_nodes.sensitivity.doe_samples import get_algo_settings
from vimseo.analysis_nodes.sensitivity.doe_samples import get_output_names
from vimseo.analysis_nodes.sensitivity.doe_samples import remove_nan_outputs
from vimseo.analysis_nodes.sensitivity.doe_samples import to_doe_result
from vimseo.analysis_nodes.sensitivity.doe_samples import to_io_dataset
from vimseo.analysis_nodes.sensitivity.sensitivity_result import SensitivityResult
from vimseo.analysis_nodes.sensitivity.sensitivity_settings import HSICAnalysisSettings
from vimseo.analysis_nodes.sensitivity.sensitivity_settings import (
    MorrisAnalysisSettings,
)
from vimseo.analysis_nodes.sensitivity.sensitivity_settings import (
    SensitivityAnalysisSettings,
)
from vimseo.config.global_configuration import _configuration as config
from vimseo.core.base_integrated_model import IntegratedModel

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from gemseo.uncertainty.sensitivity.base_sensitivity_analysis import (
        BaseSensitivityAnalysis,
    )
    from gemseo.uncertainty.sensitivity.morris_analysis import MorrisAnalysis

    from vimseo.analysis_nodes.sensitivity.sensitivity_settings import (
        BaseSensitivityAnalysisSettings,
    )


LOGGER = logging.getLogger(__name__)

_DOE_ALGORITHMS = {
    "Morris": "MorrisDOE",
    "HSIC": "OT_MONTE_CARLO",
    "Sobol": "OT_SOBOL_INDICES",
}
"""The DOE algorithms used by GEMSEO to sample the model,
bound to the names of the sensitivity analyses."""

_HSIC_DOE_ALGORITHMS = (
    "OT_MONTE_CARLO",
    "OT_RANDOM",
    "MC",
    "OT_LHS",
    "PYDOE_LHS",
    "LHS",
    UNSTRUCTURED_ALGO,
)
"""The DOE algorithms suitable for the HSIC sensitivity analysis.

They generate independent samples distributed according to the probability
distribution of the inputs, i.e. a Monte Carlo sampling
or a Latin Hypercube Sampling (LHS) that is not optimized;
the samples of :data:`.UNSTRUCTURED_ALGO` are assumed to be so."""

_LHS_SETTINGS_TO_DEFAULTS = {
    "PYDOE_LHS": {"criterion": None},
    "LHS": {"optimization": None, "strength": 1},
}
"""The settings of the LHS algorithms that make them optimized or structured,
with their values for a plain LHS, suitable for the HSIC sensitivity analysis."""

_SETTINGS_ADAPTER = TypeAdapter(SensitivityAnalysisSettings)
"""The validator of the settings of a sensitivity analysis."""


def _check_plain_lhs(doe_result: DOEResult, algo_settings: Mapping[str, Any]) -> None:
    """Check that the LHS of a HSIC analysis is not optimized.

    An optimized LHS spreads its samples, which are then not independent.

    Args:
        doe_result: The result of the DOE.
        algo_settings: The settings of the DOE algorithm.

    Raises:
        ValueError: When the LHS is optimized.
    """
    algo_name = doe_result.metadata.settings.get("algo")
    for name, default in _LHS_SETTINGS_TO_DEFAULTS.get(algo_name, {}).items():
        value = algo_settings.get(name, default)
        # The settings may be enumerations, e.g. Criterion.maximin.
        value = getattr(value, "value", value)
        if value != default:
            msg = (
                "The sensitivity analysis 'HSIC' requires a Latin Hypercube Sampling "
                f"that is not optimized, whereas the setting {name!r} of {algo_name!r} "
                f"is {value!r}."
            )
            raise ValueError(msg)


def _reset_null_mu_star(indices: MorrisAnalysis.SensitivityIndices) -> None:
    """Set to 0 the ``mu_star`` of the inputs without effect on an output.

    GEMSEO 6.3 returns 1 instead of 0, so that such an input can be ranked first.
    The indices are modified in place, since the analysis uses them for its figures.

    Args:
        indices: The indices of the Morris analysis.
    """
    for output_name, components in indices.mu_star.items():
        for component, mu_star in enumerate(components):
            if mu_star is None:  # The output is constant.
                continue

            maximum = indices.max[output_name][component]
            for input_name in mu_star:
                mu_star[input_name] = where(
                    maximum[input_name] > 0.0, mu_star[input_name], 0.0
                )


class SensitivityAnalysisNodeSettings_(BaseSettings):
    output_names: list[str] = Field(
        default=[],
        description="The names of the output variables to consider. "
        "If left to default value, all output variables of the model are "
        "considered.",
    )
    n_samples: NonNegativeInt = Field(
        default=0,
        description="The number of samples of the model, "
        "ignored with samples prepared in advance (HSIC only). "
        "If 0, the Morris analysis uses its ``n_replicates`` times "
        "the number of inputs plus one samples; "
        "the HSIC and Sobol' analyses require a number of samples.",
    )


class SensitivityAnalysisNodeSettings(SensitivityAnalysisNodeSettings_):
    """The sensitivity settings."""

    sensitivity_settings: SensitivityAnalysisSettings = Field(
        default_factory=MorrisAnalysisSettings,
        description="The settings of the sensitivity analysis, "
        "whose class selects the analysis: "
        ":class:`.MorrisAnalysisSettings`, :class:`.HSICAnalysisSettings` "
        "or :class:`.SobolAnalysisSettings`. "
        "Given as a mapping, e.g. in a workflow JSON file, "
        "its key ``sensitivity_algo`` selects the analysis: "
        "``'Morris'``, ``'HSIC'`` or ``'Sobol'``.",
    )


class StreamlitSensitivityAnalysisNodeSettings(SensitivityAnalysisNodeSettings_):
    """The sensitivity settings for the workflow dashboard."""


class SensitivityAnalysisNodeInputs(BaseInputs):
    parameter_space: ParameterSpace = ParameterSpace()
    model: IntegratedModel | None = None
    doe_result: DOEResult | None = Field(
        default=None,
        description="For the HSIC analysis only, "
        "the result of a DOE prepared in advance, e.g. by a DOEAnalysisNode, "
        "used instead of sampling the model. "
        "Its samples must be independent and distributed "
        "according to the probability distribution of the parameter space, "
        "i.e. generated by a Monte Carlo sampling "
        "('OT_MONTE_CARLO', 'OT_RANDOM' or 'MC') "
        "or by a Latin Hypercube Sampling that is not optimized "
        "('OT_LHS', 'PYDOE_LHS' or 'LHS'); "
        "an optimized Latin Hypercube Sampling or a quasi Monte Carlo sequence "
        "is not suitable. "
        "The samples with a NaN output, e.g. a failed evaluation, are removed. "
        "The Morris and Sobol' analyses always sample the model, "
        "since their indices depend on the structure of their DOE.",
    )
    dataset: Dataset | None = Field(
        default=None,
        description="For the HSIC analysis only, "
        "samples not generated by a DOE, "
        "e.g. measurements or runs searched in an archive, "
        "with an input group and an output group, "
        "used instead of sampling the model. "
        "The samples must be independent and distributed "
        "according to the probability distribution of the inputs, "
        "which cannot be checked. "
        "They are wrapped into a DOE result whose DOE algorithm is "
        f"{UNSTRUCTURED_ALGO!r}. "
        "Give either ``dataset`` or ``doe_result``, not both.",
    )


class SensitivityAnalysisNode(BaseCompositeAnalysisNode):
    """Run a sensitivity analysis on the outputs of an :class:`~.IntegratedModel` over a
    :class:`~.gemseo.algos.parameter_space.ParameterSpace`.

    The sensitivity analysis of GEMSEO samples the model, except for a HSIC analysis
    of samples prepared in advance. The samples are the result of the DOE
    sub-analysis node.
    """

    result: SensitivityResult

    _INPUTS = SensitivityAnalysisNodeInputs

    _SETTINGS = SensitivityAnalysisNodeSettings

    _STREAMLIT_SETTINGS = StreamlitSensitivityAnalysisNodeSettings

    def __init__(
        self,
        root_directory: str | Path = config.root_directory,
        directory_naming_method: DirectoryNamingMethod = DirectoryNamingMethod.NUMBERED,
        working_directory: str | Path = config.working_directory,
        **options,
    ):
        super().__init__(
            sub_analysis_nodes=[DOEAnalysisNode()],
            root_directory=root_directory,
            directory_naming_method=directory_naming_method,
            working_directory=working_directory,
            **options,
        )
        self.result = SensitivityResult()

    @BaseCompositeAnalysisNode._validate
    def execute(
        self,
        inputs: SensitivityAnalysisNodeInputs = None,
        settings: SensitivityAnalysisNodeSettings = None,
        **options,
    ) -> SensitivityResult:
        model = options["model"]
        # The options of the analysis node hold the settings dumped into a mapping.
        sensitivity_settings = _SETTINGS_ADAPTER.validate_python(
            options["sensitivity_settings"]
        )
        if model is not None:
            self.result.metadata.model = model.description

        doe_result = options["doe_result"]
        samples = options["dataset"]
        if samples is not None or doe_result is not None:
            analysis, doe_result = self.__prepare_analysis(
                sensitivity_settings, doe_result, samples, options["output_names"]
            )
        elif model is None:
            msg = "Either a model or the result of a DOE must be provided."
            raise ValueError(msg)
        else:
            analysis, doe_result = self.__sample_model(
                model, sensitivity_settings, options
            )

        self._sub_analysis_nodes["DOEAnalysisNode"].result = doe_result
        self.result.analysis = analysis
        output_names = analysis.default_output_names
        self.result.metadata.report["doe_dataset_name"] = doe_result.dataset.name
        self.result.metadata.report["output_names"] = output_names
        self.result.indices = analysis.compute_indices(
            **sensitivity_settings.get_indices_settings()
        )
        if isinstance(sensitivity_settings, MorrisAnalysisSettings):
            _reset_null_mu_star(self.result.indices)
        n_components = analysis.dataset.variable_names_to_n_components
        self.result.variable_dimensions = {
            name: n_components[name] for name in [*analysis.input_names, *output_names]
        }
        return self.result

    @staticmethod
    def __prepare_analysis(
        sensitivity_settings: BaseSensitivityAnalysisSettings,
        doe_result: DOEResult | None,
        samples: Dataset | None,
        output_names: list[str],
    ) -> tuple[BaseSensitivityAnalysis, DOEResult]:
        """Create a HSIC analysis from samples prepared in advance.

        Args:
            sensitivity_settings: The settings of the sensitivity analysis.
            doe_result: The result of a DOE prepared in advance, if any.
            samples: The samples not generated by a DOE, if any.
            output_names: The names of the outputs to consider.
                If empty, all the outputs of the samples.

        Returns:
            The sensitivity analysis and the result of the DOE.

        Raises:
            ValueError: When the analysis is not a HSIC one,
                when both a DOE result and samples are given
                or when the DOE is not suitable.
        """
        if not isinstance(sensitivity_settings, HSICAnalysisSettings):
            msg = (
                f"The sensitivity analysis {sensitivity_settings.sensitivity_algo!r} "
                "samples the model itself; "
                "only the HSIC analysis uses samples prepared in advance."
            )
            raise ValueError(msg)  # ruff: ignore[type-check-without-type-error]

        if samples is not None:
            if doe_result is not None:
                msg = "A DOE result and a dataset cannot be provided together."
                raise ValueError(msg)

            LOGGER.warning(
                "The samples of the dataset are assumed to be independent and "
                "distributed according to the probability distribution of the inputs, "
                "which cannot be checked."
            )
            doe_result = to_doe_result(samples)

        _check_plain_lhs(
            doe_result, get_algo_settings(doe_result, _HSIC_DOE_ALGORITHMS, "HSIC")
        )
        dataset = to_io_dataset(
            doe_result.dataset, get_output_names(doe_result.dataset, output_names)
        )
        remove_nan_outputs(dataset)
        return create_sensitivity_analysis("HSIC", samples=dataset), doe_result

    @staticmethod
    def __sample_model(
        model: IntegratedModel,
        sensitivity_settings: BaseSensitivityAnalysisSettings,
        options: Mapping[str, Any],
    ) -> tuple[BaseSensitivityAnalysis, DOEResult]:
        """Create a sensitivity analysis sampling the model.

        Args:
            model: The model.
            sensitivity_settings: The settings of the sensitivity analysis.
            options: The options of the analysis node.

        Returns:
            The sensitivity analysis and the result of its DOE.

        Raises:
            ValueError: When the number of samples
                of a HSIC or Sobol' analysis is zero,
                or when an output of a Morris or Sobol' analysis is NaN.
        """
        algo = sensitivity_settings.sensitivity_algo
        n_samples = options["n_samples"]
        if not n_samples and not isinstance(
            sensitivity_settings, MorrisAnalysisSettings
        ):
            msg = f"The sensitivity analysis {algo!r} requires a number of samples."
            raise ValueError(msg)

        sampling_settings = sensitivity_settings.get_sampling_settings()
        analysis = create_sensitivity_analysis(algo)
        dataset = analysis.compute_samples(
            [model],
            options["parameter_space"],
            n_samples,
            output_names=options["output_names"]
            or model.get_output_data_names(remove_metadata=True),
            **sampling_settings,
        )
        if isinstance(sensitivity_settings, HSICAnalysisSettings):
            remove_nan_outputs(dataset)
        else:
            # Each sample is used by position in the design of the DOE.
            check_no_nan_output(dataset, algo)

        doe_dataset = dataset.copy()
        # The metadata of the analysis, e.g. its parameter space, are not samples.
        doe_dataset.misc = {}
        doe_result = DOEResult(dataset=doe_dataset)
        doe_result.metadata.model = model.description
        doe_result.metadata.settings = {
            "algo": _DOE_ALGORITHMS[algo],
            "n_samples": len(doe_dataset),
            "algo_settings": sampling_settings,
        }
        return analysis, doe_result
