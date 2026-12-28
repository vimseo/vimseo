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

"""A verification result and verification case description.."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field
from json import dumps
from typing import TYPE_CHECKING
from typing import ClassVar

from gemseo.datasets.dataset import Dataset
from gemseo.datasets.io_dataset import IODataset
from numpy import atleast_1d
from pandas import DataFrame
from pydantic import Field

from vimseo.analysis_nodes.base_analysis_node import BaseResult
from vimseo.analysis_nodes.error_map_aggregation import ErrorMapAggregation
from vimseo.analysis_nodes.result_visualization import BasePlotSettings
from vimseo.analysis_nodes.result_visualization import create_figure
from vimseo.analysis_nodes.result_visualization import flatten_numbers
from vimseo.analysis_nodes.result_visualization import to_cell
from vimseo.utilities.json_grammar_utils import EnhancedJSONEncoder

if TYPE_CHECKING:
    from vimseo.analysis_nodes.result_visualization import Figure
    from vimseo.core.model_description import ModelDescription

CASE_DESCRIPTION_TYPE = Mapping[str, str | list[str]]


class VerificationVisualizationSettings(BasePlotSettings):
    metric_names: tuple[str, ...] = Field(
        default=(),
        description="The names of the error metrics to visualize. "
        "If empty, use all the metrics of the verification.",
    )
    output_names: tuple[str, ...] = Field(
        default=(),
        description="The names of the outputs whose error histograms are plotted. "
        "If empty, use all the outputs of the verification.",
    )
    input_names: tuple[str, ...] = Field(
        default=(),
        description="The names of the inputs shown in the plots. "
        "If empty, use all the inputs.",
    )
    error_map_slice_input_name: str = Field(
        default="",
        description="The name of the input defining the slices of the error map: "
        "a map of the two other inputs is drawn for each of its values. "
        "It needs exactly three varying scalar inputs, selected with ``input_names`` "
        "if there are more. If empty, a map is drawn for each pair of inputs.",
    )
    error_map_aggregation: ErrorMapAggregation = Field(
        default=ErrorMapAggregation.MEAN,
        description="How the errors of the samples located in a same cell of the error "
        "map are aggregated.",
    )
    error_map_n_bins: int = Field(
        default=5,
        ge=1,
        description="The number of intervals of the inputs having many values "
        "in the error map.",
    )


class SolutionVerificationCaseVisualizationSettings(BasePlotSettings):
    output_name: str = Field(
        default="",
        description="The name of the output on which convergence is studied. "
        "If empty, use the output of the solution verifications.",
    )
    normalize_index_output: int | None = Field(
        default=None,
        description="The index of the CPU time used to normalize the output, "
        "so that the output of each convergence trajectory is equal to one at this "
        "location. If ``None``, the output is not normalized.",
    )
    dark_mode: bool = Field(default=False, description="Whether to use dark mode.")


@dataclass
class VerificationResult(BaseResult):
    """The result of a verification of a model."""

    _PREFIX_KEY: ClassVar[str] = "reference_name"

    _PLOT_SETTINGS: ClassVar[type[BasePlotSettings]] = VerificationVisualizationSettings

    simulation_and_reference: Dataset | None = None
    """A Dataset containing the input variables (where the model is executed), the model
    output variables and the reference output variables."""

    element_wise_metrics: Dataset | None = None
    """A Dataset containing the input variables and the metrics comparing the reference
    outputs with the model outputs."""

    integrated_metrics: Mapping[str, Mapping[str, float]] | None = None
    """A dictionary mapping variable names and metric names to integrated metric
    values."""

    description: CASE_DESCRIPTION_TYPE = field(default_factory=dict)
    """A description of the verification case."""

    def _fill_metadata(
        self,
        case_description: CASE_DESCRIPTION_TYPE | None,
        model_description: ModelDescription,
    ):
        """Fill the metadata related to Verification."""
        if case_description:
            self.description = case_description
        self.metadata.model = model_description

    def __str__(self):
        from gemseo.utils.string_tools import MultiLineString

        text = MultiLineString()
        text.add(
            dumps(self.metadata, sort_keys=True, indent=4, cls=EnhancedJSONEncoder)
        )
        text.add("Integrated metrics:")
        text.indent()
        for k, v in self.integrated_metrics.items():
            text.add(f"{k}: {v}")
        text.dedent()
        text.add("Element-wise metrics:")
        text.add(repr(self.element_wise_metrics))
        text.add("")
        text.add("Simulation and references:")
        text.add(repr(self.simulation_and_reference))
        text.add("")
        return str(text)

    def get_plot_choices(self) -> dict[str, list[str]]:
        if self.element_wise_metrics is None or not self.integrated_metrics:
            return {}

        from vimseo.analysis_nodes.post_analysis_nodes.error_map_plot import (
            get_varying_inputs,
        )

        input_names = self.element_wise_metrics.get_variable_names(
            IODataset.INPUT_GROUP
        )
        varying_input_names = list(get_varying_inputs(self.element_wise_metrics))
        return {
            "metric_names": list(self.integrated_metrics),
            "output_names": list(
                dict.fromkeys(
                    name
                    for output_names in self.integrated_metrics.values()
                    for name in output_names
                )
            ),
            **({"input_names": input_names} if input_names else {}),
            # The slices need exactly three inputs.
            **(
                {"error_map_slice_input_name": varying_input_names}
                if len(varying_input_names) == 3
                else {}
            ),
        }

    def _create_figures(
        self, settings: VerificationVisualizationSettings
    ) -> dict[str, Figure]:
        if self.element_wise_metrics is None or not self.integrated_metrics:
            return {}

        from gemseo.post.dataset.scatter_plot_matrix import ScatterMatrix

        from vimseo.analysis_nodes.post_analysis_nodes.error_map_plot import ErrorMap
        from vimseo.analysis_nodes.post_analysis_nodes.verification_plots import (
            ErrorMetricHistogramPlotter,
        )
        from vimseo.analysis_nodes.verification.base_verification import (
            _comparison_renaming,
        )
        from vimseo.analysis_nodes.verification.base_verification import (
            _prepare_overall_dataset,
        )

        figures = {}
        input_names = [
            name
            for name in self.element_wise_metrics.get_variable_names(
                group_name=IODataset.INPUT_GROUP
            )
            if not settings.input_names or name in settings.input_names
        ]
        for metric_name in settings.metric_names or tuple(self.integrated_metrics):
            output_names = settings.output_names or tuple(
                self.integrated_metrics[metric_name]
            )
            if input_names:
                dataset = _prepare_overall_dataset(
                    self,
                    [metric_name],
                    self.simulation_and_reference.get_variable_names(
                        IODataset.OUTPUT_GROUP
                    ),
                    renamer=_comparison_renaming,
                    add_output_data=True,
                )
                # The scalar errors versus the inputs, to see where the error is large.
                sizes = dataset.variable_names_to_n_components
                scalar_output_names = [
                    name
                    for name in output_names
                    if sizes.get(_comparison_renaming(name, metric_name)) == 1
                ]
                metric_names = [
                    _comparison_renaming(name, metric_name)
                    for name in scalar_output_names
                ]
                variable_names = [*input_names, *metric_names]
                scatter_matrix = ScatterMatrix(
                    dataset, variable_names=variable_names, kde=False
                )
                # Large enough for the long names of the metrics.
                scatter_matrix.fig_size = (3.0 * len(variable_names),) * 2
                figures[f"errors_vs_inputs_{metric_name}"] = scatter_matrix.execute(
                    save=False, show=False
                )[0]
                for output_name in scalar_output_names:
                    figures[f"error_map_{metric_name}_{output_name}"] = create_figure(
                        ErrorMap,
                        self.element_wise_metrics,
                        metric_name,
                        output_name,
                        input_names=settings.input_names,
                        slice_input_name=settings.error_map_slice_input_name,
                        aggregation=settings.error_map_aggregation,
                        n_bins=settings.error_map_n_bins,
                    )

            for output_name in output_names:
                figures[f"error_metric_histogram_{metric_name}_{output_name}"] = (
                    create_figure(
                        ErrorMetricHistogramPlotter,
                        self.element_wise_metrics,
                        metric_name,
                        output_name,
                    )
                )
        return figures

    def get_key_values(self) -> dict[str, float]:
        return flatten_numbers(self.integrated_metrics or {})


@dataclass
class SolutionVerificationResult(VerificationResult):
    """The result of a convergence verification of a model."""

    _PLOT_SETTINGS: ClassVar[type[BasePlotSettings]] = BasePlotSettings

    cross_validation: dict = field(default_factory=dict)
    """The cross validation on the extrapolated quantities."""

    def get_plot_choices(self) -> dict[str, list[str]]:
        # The figures of a convergence have no setting selecting names.
        return {}

    extrapolation: dict = field(default_factory=dict)
    r"""The extrapolated quantities and associated uncertainty.

    Uncertainty is expressed as the median absolute deviation (MAD). A 95% confidence
    interval, assuming a normal distribution for q and beta, is obtained with $median \pm
    2 MAD$. The Relative Discretization Error (RDE) is given from the finest to the
    coarsest mesh.
    """

    # TODO implement value in execute()
    error_default_element_size: Mapping[str, float] = field(default_factory=dict)
    """The error metrics for the default element size."""

    def __str__(self):
        from gemseo.utils.string_tools import MultiLineString

        text = MultiLineString()
        text.add(super().__str__())
        method = self.extrapolation.get("q_converged_method")
        if method is not None:
            text.add(
                f"Converged value: {self.extrapolation.get('q_converged')} "
                f"(method: {method})"
            )
            if method != "richardson":
                text.add(
                    "  WARNING: Richardson extrapolation failed (nan); a palliative "
                    "was used instead of the reference method."
                )
            text.add("")
        text.add("Richardson extrapolation:")
        text.add(repr(self.extrapolation))
        text.add("")
        text.add("Cross validation on Richardson extrapolation:")
        text.add(repr(self.cross_validation))
        return str(text)

    def _create_figures(self, settings: BasePlotSettings) -> dict[str, Figure]:
        if self.simulation_and_reference is None:
            return {}

        from vimseo.analysis_nodes.post_analysis_nodes.verification_plots import (
            ConvergenceCrossValidationPlotter,
        )
        from vimseo.analysis_nodes.post_analysis_nodes.verification_plots import (
            ConvergenceFitPlotter,
        )
        from vimseo.analysis_nodes.post_analysis_nodes.verification_plots import (
            ErrorVersusElementSizePlotter,
        )
        from vimseo.analysis_nodes.post_analysis_nodes.verification_plots import (
            RelativeErrorVersusCpuTimePlotter,
        )
        from vimseo.analysis_nodes.post_analysis_nodes.verification_plots import (
            RelativeErrorVersusElementSizePlotter,
        )
        from vimseo.core.model_metadata import MetaDataNames
        from vimseo.utilities.file_utils import camel_case_to_snake_case

        plotter_classes = [
            ConvergenceCrossValidationPlotter,
            ConvergenceFitPlotter,
            ErrorVersusElementSizePlotter,
            RelativeErrorVersusElementSizePlotter,
        ]
        if MetaDataNames.cpu_time in self.simulation_and_reference.get_variable_names(
            group_name=IODataset.OUTPUT_GROUP
        ):
            plotter_classes.append(RelativeErrorVersusCpuTimePlotter)

        return {
            # The key does not depend on the suffix of the name of the plotter class.
            camel_case_to_snake_case(
                plotter_class.__name__.removesuffix("Plotter")
            ): create_figure(plotter_class, self)
            for plotter_class in plotter_classes
        }

    def _create_tables(self) -> dict[str, DataFrame]:
        tables = super()._create_tables()
        tables.pop("extrapolation", None)
        tables.pop("cross_validation", None)
        extrapolation = self._get_extrapolation_table()
        if extrapolation is not None:
            tables["extrapolation"] = extrapolation
        if self.cross_validation:
            # A row per fold of the cross validation.
            tables["cross_validation"] = DataFrame.from_dict(
                {
                    fold: {
                        "element_sizes": to_cell(values.get("h")),
                        "extrapolated_value": to_cell(values.get("q_extrap")),
                        "convergence_order": to_cell(values.get("beta")),
                    }
                    for fold, values in self.cross_validation.items()
                },
                orient="index",
            )
        return tables

    def _get_extrapolation_table(self) -> DataFrame | None:
        """Return the extrapolated quantities with their 95% error bands.

        The error band of the extrapolated value and of the convergence order is
        the median plus or minus twice the median absolute deviation.
        """
        extrapolation = self.extrapolation
        if not extrapolation:
            return None

        rows = {}
        for name, key in (
            ("extrapolated_value", "q_extrap"),
            ("convergence_order", "beta"),
        ):
            if key not in extrapolation:
                continue
            value = to_cell(extrapolation[key])
            mad = to_cell(extrapolation.get(f"{key}_mad"))
            has_band = isinstance(value, float) and isinstance(mad, float)
            rows[name] = {
                "value": value,
                "lower_bound": value - 2 * mad if has_band else None,
                "upper_bound": value + 2 * mad if has_band else None,
            }

        for key in ("gci", "gci_1", "gci_2"):
            values = extrapolation.get(key)
            if values is None:
                continue
            bands = extrapolation.get(f"{key}_error_band", [None, None])
            for index, mesh in enumerate(("coarsest", "finest")):
                band = (
                    atleast_1d(bands[index]).ravel() if bands[index] is not None else []
                )
                rows[f"{key}_{mesh}"] = {
                    "value": to_cell(atleast_1d(values).ravel()[index]),
                    "lower_bound": to_cell(band[0]) if len(band) == 2 else None,
                    "upper_bound": to_cell(band[1]) if len(band) == 2 else None,
                }

        if "rde" in extrapolation:
            band = atleast_1d(extrapolation.get("rde_error_band", [])).ravel()
            rows["rde"] = {
                "value": to_cell(extrapolation["rde"]),
                "lower_bound": to_cell(band[0]) if band.size == 2 else None,
                "upper_bound": to_cell(band[1]) if band.size == 2 else None,
            }

        if "q_converged" in extrapolation:
            rows["converged_value"] = {
                "value": to_cell(extrapolation["q_converged"]),
                "lower_bound": None,
                "upper_bound": None,
            }

        return DataFrame.from_dict(rows, orient="index") if rows else None

    def get_key_values(self) -> dict[str, float]:
        key_values = super().get_key_values()
        extrapolation = self._get_extrapolation_table()
        if extrapolation is not None:
            key_values.update(flatten_numbers(extrapolation["value"].to_dict()))
        return key_values


@dataclass
class SolutionVerificationCaseResult(BaseResult):
    """A result from a solution verification case."""

    _PLOT_SETTINGS: ClassVar[type[SolutionVerificationCaseVisualizationSettings]] = (
        SolutionVerificationCaseVisualizationSettings
    )

    convergence_data: DataFrame | None = None
    """A DataFrame containing the convergence data used for the verification."""

    def _create_figures(
        self, settings: SolutionVerificationCaseVisualizationSettings
    ) -> dict[str, Figure]:
        if self.convergence_data is None:
            return {}

        from vimseo.analysis_nodes.post_analysis_nodes.verification_case_plots import (
            ConvergenceCase,
        )
        from vimseo.analysis_nodes.post_analysis_nodes.verification_case_plots import (
            CpuTimeCompromiseCase,
        )

        misc = self.metadata.misc
        return {
            name: create_figure(
                plotter_class,
                self.convergence_data,
                misc["nb_meshes"],
                misc["element_size_variable_name"],
                settings.output_name or misc["output_name"],
                normalize_index_output=settings.normalize_index_output,
                hovering_variables=misc["variable_names"],
                dark_mode=settings.dark_mode,
            )
            for name, plotter_class in (
                ("convergence", ConvergenceCase),
                ("cpu_time_compromise", CpuTimeCompromiseCase),
            )
        }
