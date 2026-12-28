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
from collections import defaultdict
from collections.abc import Mapping
from collections.abc import Sequence
from copy import deepcopy
from dataclasses import dataclass
from typing import TYPE_CHECKING
from typing import ClassVar

from gemseo.datasets.io_dataset import IODataset
from numpy import array
from numpy import full
from numpy import hypot
from numpy import isfinite
from numpy import mean
from numpy import ndarray
from pandas import DataFrame
from pandas import option_context
from pydantic import Field

from vimseo.analysis_nodes.base_analysis_node import BaseResult
from vimseo.analysis_nodes.error_map_aggregation import ErrorMapAggregation
from vimseo.analysis_nodes.result_visualization import BasePlotSettings
from vimseo.analysis_nodes.result_visualization import create_figure
from vimseo.analysis_nodes.result_visualization import flatten_numbers
from vimseo.analysis_nodes.validation.validation_point_result import (
    ValidationPointResult,
)
from vimseo.core.run_context import new_run_id
from vimseo.utilities.datasets import GROUP_SEPARATORS
from vimseo.utilities.datasets import dataframe_to_dataset
from vimseo.utilities.datasets import dataset_to_dataframe

if TYPE_CHECKING:
    from collections.abc import Iterable

    from gemseo.datasets.dataset import Dataset

    from vimseo.analysis_nodes.result_visualization import Figure


LOGGER = logging.getLogger(__name__)


class ValidationCaseVisualizationSettings(BasePlotSettings):
    metric_names: tuple[str, ...] = Field(
        default=(),
        description="The names of the error metrics to visualize. "
        "If empty, use all the metrics of the validation case.",
    )
    output_names: tuple[str, ...] = Field(
        default=(),
        description="The names of the outputs to visualize. "
        "If empty, use all the outputs of the validation case.",
    )
    input_names: tuple[str, ...] = Field(
        default=(),
        description="The names of the inputs shown in the plots. "
        "If empty, use all the inputs.",
    )
    threshold: float | None = Field(
        default=None,
        description="The threshold used as mid-point for the color bar of the "
        "parallel coordinates plot.",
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
        description="How the errors of the points located in a same cell of the error "
        "map are aggregated.",
    )
    error_map_n_bins: int = Field(
        default=5,
        ge=1,
        description="The number of intervals of the inputs having many values "
        "in the error map.",
    )


@dataclass
class ValidationCaseResult(BaseResult):
    """The result of a validation case."""

    _PLOT_SETTINGS: ClassVar[type[ValidationCaseVisualizationSettings]] = (
        ValidationCaseVisualizationSettings
    )

    element_wise_metrics: IODataset | None = None

    integrated_metrics: Mapping[str, Mapping[str, float]] | None = None
    """A dictionary mapping variable names and metric names to integrated metric values
    corresponding the each validation point (i.e. each sample of the reference data)."""

    stochastic_point_results: Sequence[ValidationPointResult] = ()

    def __str__(self) -> str:
        lines = []
        title = self.metadata.report.get("title")
        if title:
            lines.append(title)
        model = self.metadata.model
        if model is not None:
            lines.append(f"Model: {model.name}, load case {model.load_case.name}")
        if self.metadata.analysis_node_run_id:
            lines.append(f"Analysis node run: {self.metadata.analysis_node_run_id}")
        if self.integrated_metrics:
            lines.append("Integrated metrics:")
            for metric_name, values in self.integrated_metrics.items():
                lines.append(f"   {metric_name}:")
                lines.extend(
                    f"      {output_name}: {value:.6g}"
                    for output_name, value in values.items()
                )
        if self.element_wise_metrics is not None:
            lines.append("Element-wise metrics:")
            # All the rows and columns are displayed, the columns in blocks fitting
            # the width, each block with its own headers.
            with (
                option_context("display.max_rows", None, "display.max_columns", None),
                option_context("display.width", 88),
            ):
                lines.append(str(self.element_wise_metrics))
        return "\n".join(lines)

    def _get_common_values(self, data_list: Sequence[list]) -> list:
        """Get the common values across all lists in data_list."""
        common_values = set(data_list[0])
        for data in data_list[1:]:
            common_values.intersection_update(data)
        return sorted(common_values)

    def _add_averaged_point(
        self,
        src_group_name: str,
        dataset: Dataset,
        data: dict[str, list],
        output_group_name: str,
    ):
        """Average validation point data and add to case dictionary."""
        group_data = dataset.get_view(group_names=[src_group_name]).copy()
        group_data.columns = group_data.get_columns(as_tuple=False)
        group_data = group_data.mean().to_dict()
        for name, value in group_data.items():
            data[
                f"{name}{GROUP_SEPARATORS[0]}{output_group_name}{GROUP_SEPARATORS[1]}"
            ].append(value)

    def set_from_point_results(self, results: Iterable[ValidationPointResult]):

        # TODO check that all points have common settings
        self.stochastic_point_results = results
        # The case has its own identity, whereas it gets the settings of its points:
        # sharing the metadata of a point would give the case the identifier of this
        # point, and modifying the metadata of the case would modify the ones of the
        # point.
        self.metadata = deepcopy(results[0].metadata)
        self.metadata.analysis_node_run_id = new_run_id()
        self.metadata.parent_analysis_node_run_id = ""
        self.metadata.child_analysis_node_run_ids = tuple(
            result.metadata.analysis_node_run_id
            for result in results
            if result.metadata.analysis_node_run_id
        )
        self.metadata.simulation_run_ids = tuple(
            dict.fromkeys(
                run_id
                for result in results
                for run_id in result.metadata.simulation_run_ids
            )
        )
        self.metadata.misc.pop("analysis_node_name", None)

        metric_names = self._get_common_values([
            result.metadata.settings["metric_names"] for result in results
        ])
        output_names = self._get_common_values([
            result.metadata.report["measured_output_names"] for result in results
        ])

        data = defaultdict(list)
        for result in results:
            for name, value in result.nominal_data.items():
                # data is then converted to dataframe.
                # arrays are stringified because they could be of different lengths
                if isinstance(value, ndarray) and value.size > 1:
                    value = str(value)
                data[f"{name}{GROUP_SEPARATORS[0]}Nominal{GROUP_SEPARATORS[1]}"].append(
                    value
                )
            for metric_name in metric_names:
                for name, value in result.integrated_metrics[metric_name].items():
                    data[
                        f"{name}{GROUP_SEPARATORS[0]}{metric_name}{GROUP_SEPARATORS[1]}"
                    ].append(value)
            self._add_averaged_point(
                IODataset.INPUT_GROUP,
                result.simulated_data,
                data,
                IODataset.INPUT_GROUP,
            )
            self._add_averaged_point(
                IODataset.OUTPUT_GROUP,
                result.simulated_data,
                data,
                IODataset.OUTPUT_GROUP,
            )
            self._add_averaged_point(
                IODataset.INPUT_GROUP, result.measured_data, data, "ReferenceInputs"
            )
            self._add_averaged_point(
                IODataset.OUTPUT_GROUP, result.measured_data, data, "ReferenceOutputs"
            )

        df = DataFrame.from_dict(data)
        self.element_wise_metrics = dataframe_to_dataset(df)

        # The case integrated metric is the mean of integrated metrics of each validation point.
        self.integrated_metrics = defaultdict(dict)
        for metric_name in metric_names:
            for output_name in output_names:
                self.integrated_metrics[metric_name][output_name] = mean(
                    df[
                        f"{output_name}{GROUP_SEPARATORS[0]}{metric_name}{GROUP_SEPARATORS[1]}"
                    ]
                )

    def get_plot_choices(self) -> dict[str, list[str]]:
        if self.element_wise_metrics is None or not self.integrated_metrics:
            return {}

        from vimseo.analysis_nodes.post_analysis_nodes.error_map_plot import (
            get_varying_inputs,
        )

        varying_input_names = (
            []
            if self.stochastic_point_results
            else list(get_varying_inputs(self.element_wise_metrics))
        )
        return {
            "metric_names": list(self.integrated_metrics),
            "output_names": list(
                dict.fromkeys(
                    name
                    for output_names in self.integrated_metrics.values()
                    for name in output_names
                )
            ),
            "input_names": self.element_wise_metrics.get_variable_names(
                IODataset.INPUT_GROUP
            ),
            # The slices need exactly three inputs.
            **(
                {"error_map_slice_input_name": varying_input_names}
                if len(varying_input_names) == 3
                else {}
            ),
        }

    def _get_uncertainties(
        self, output_name: str
    ) -> tuple[ndarray | None, ndarray | None]:
        """Return the uncertainties of the reference and simulated values of an output.

        For stochastic points, the uncertainty of a point combines the dispersion of its
        samples with the uncertainty given in the settings, i.e. the type B uncertainty
        of the measurement or the uncertainty inherent to the model. For deterministic
        points, only the type B uncertainty of the measurement can be known.

        Args:
            output_name: The name of the output.

        Returns:
            The standard deviations of the reference values and of the simulated values
            for each point, ``None`` when they are unknown.
        """
        if not self.stochastic_point_results:
            uncertainty = (self.metadata.settings.get("typeb_uncertainties") or {}).get(
                output_name
            )
            if uncertainty is None:
                return None, None
            return full(len(self.element_wise_metrics), float(uncertainty)), None

        uncertainties = ([], [])
        for point in self.stochastic_point_results:
            for values, data, setting_name in zip(
                uncertainties,
                (point.measured_data, point.simulated_data),
                ("typeb_uncertainties", "simulated_uncertainties"),
                strict=True,
            ):
                samples = data.get_view(
                    group_names=IODataset.OUTPUT_GROUP, variable_names=output_name
                ).to_numpy(dtype=float)
                samples = samples[isfinite(samples)]
                dispersion = samples.std(ddof=1) if samples.size > 1 else 0.0
                values.append(
                    hypot(
                        dispersion,
                        (point.metadata.settings.get(setting_name) or {}).get(
                            output_name, 0.0
                        ),
                    )
                )
        return array(uncertainties[0]), array(uncertainties[1])

    def _create_figures(
        self, settings: ValidationCaseVisualizationSettings
    ) -> dict[str, Figure]:
        if self.element_wise_metrics is None or not self.integrated_metrics:
            return {}

        from vimseo.analysis_nodes.post_analysis_nodes.error_map_plot import ErrorMap
        from vimseo.analysis_nodes.post_analysis_nodes.error_scatter_matrix_plot import (
            ErrorScatterMatrix,
        )
        from vimseo.analysis_nodes.post_analysis_nodes.metric_bar_plot import (
            IntegratedMetricBars,
        )
        from vimseo.analysis_nodes.post_analysis_nodes.parallel_coordinates_plot import (
            ParallelCoordinates,
        )
        from vimseo.analysis_nodes.post_analysis_nodes.predict_vs_true_plot import (
            PredictVsTrue,
        )

        figures = {}
        metric_names = settings.metric_names or tuple(self.integrated_metrics)
        for metric_name in metric_names:
            output_names = settings.output_names or tuple(
                self.integrated_metrics[metric_name]
            )
            for output_name in output_names:
                variable_names = (
                    [*settings.input_names, output_name] if settings.input_names else []
                )
                df = self.element_wise_metrics.get_view(
                    group_names=[IODataset.INPUT_GROUP, metric_name],
                    variable_names=variable_names,
                ).copy()
                df.columns = df.get_columns(as_tuple=False)
                suffix = f"{metric_name}_{output_name}"
                figures[f"parallel_coordinates_{suffix}"] = create_figure(
                    ParallelCoordinates,
                    df,
                    metric_name,
                    output_name,
                    threshold=settings.threshold,
                )

                # These plots expect variable names with group suffixes.
                df = dataset_to_dataframe(
                    self.element_wise_metrics,
                    variable_names=variable_names,
                    suffix_by_group=True,
                )
                figures[f"error_scatter_matrix_{suffix}"] = create_figure(
                    ErrorScatterMatrix, df, metric_name, output_name
                )
                reference_uncertainties, simulated_uncertainties = (
                    self._get_uncertainties(output_name)
                )
                figures[f"predict_vs_true_{suffix}"] = create_figure(
                    PredictVsTrue,
                    df,
                    metric_name,
                    output_name,
                    reference_uncertainties=reference_uncertainties,
                    simulated_uncertainties=simulated_uncertainties,
                )
                # The inputs of a stochastic point are the means of its samples, whose
                # noise would be taken for a variation of the inputs.
                if not self.stochastic_point_results:
                    figures[f"error_map_{suffix}"] = create_figure(
                        ErrorMap,
                        self.element_wise_metrics,
                        metric_name,
                        output_name,
                        input_names=settings.input_names,
                        slice_input_name=settings.error_map_slice_input_name,
                        aggregation=settings.error_map_aggregation,
                        n_bins=settings.error_map_n_bins,
                    )

            figures[f"integrated_metric_bars_{metric_name}"] = create_figure(
                IntegratedMetricBars, self.integrated_metrics, metric_name
            )
        return figures

    def get_key_values(self) -> dict[str, float]:
        key_values = flatten_numbers(self.integrated_metrics or {})
        if self.element_wise_metrics is None or not self.integrated_metrics:
            return key_values

        # The metrics of each validation point, e.g. "AreaMetric.y.point_0".
        for metric_name, output_names in self.integrated_metrics.items():
            if metric_name not in self.element_wise_metrics.group_names:
                continue
            variable_names = self.element_wise_metrics.get_variable_names(metric_name)
            for output_name in output_names:
                if output_name not in variable_names:
                    continue
                values = self.element_wise_metrics.get_view(
                    group_names=metric_name, variable_names=output_name
                ).to_numpy()
                key_values.update(
                    flatten_numbers({
                        f"{metric_name}.{output_name}.point_{i}": value
                        for i, value in enumerate(values[:, 0])
                    })
                )
        return key_values
