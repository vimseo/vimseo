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
"""The settings of the sensitivity analyses.

A sensitivity analysis has its own settings,
e.g. the number of trajectories of a Morris analysis
or the estimator of the Sobol' indices,
passed to the :class:`.SensitivityAnalysisNode` as ``sensitivity_settings``,
like the settings of the optimizer of a :class:`.CalibrationStep`.
The class of the settings selects the sensitivity analysis:
its field ``sensitivity_algo`` names it,
e.g. in the settings read from a workflow JSON file.

The settings either drive the sampling of the model
by :meth:`~gemseo.uncertainty.sensitivity.base_sensitivity_analysis.BaseSensitivityAnalysis.compute_samples`
or the estimation of the indices
by :meth:`~gemseo.uncertainty.sensitivity.base_sensitivity_analysis.BaseSensitivityAnalysis.compute_indices`.
"""

from __future__ import annotations

from typing import Annotated
from typing import Any
from typing import ClassVar
from typing import Literal

from gemseo.uncertainty.sensitivity.hsic_analysis import HSICAnalysis
from gemseo.uncertainty.sensitivity.sobol_analysis import SobolAnalysis
from gemseo.utils.seeder import SEED
from pydantic import Field
from pydantic import NonNegativeInt
from pydantic import PositiveInt
from pydantic import model_validator

from vimseo.analysis_nodes.base_settings import BaseSettings


class BaseSensitivityAnalysisSettings(BaseSettings):
    """The settings of a sensitivity analysis."""

    sensitivity_algo: str
    """The name of the sensitivity analysis."""

    _SAMPLING_SETTING_NAMES: ClassVar[tuple[str, ...]] = ()
    """The names of the settings driving the sampling of the model."""

    def get_sampling_settings(self) -> dict[str, Any]:
        """Return the settings of the sampling of the model.

        Returns:
            The settings passed to
            :meth:`~gemseo.uncertainty.sensitivity.base_sensitivity_analysis.BaseSensitivityAnalysis.compute_samples`.
        """
        return self.model_dump(include=set(self._SAMPLING_SETTING_NAMES))

    def get_indices_settings(self) -> dict[str, Any]:
        """Return the settings of the estimation of the sensitivity indices.

        Returns:
            The settings passed to
            :meth:`~gemseo.uncertainty.sensitivity.base_sensitivity_analysis.BaseSensitivityAnalysis.compute_indices`.
        """
        return self.model_dump(
            exclude={"sensitivity_algo", *self._SAMPLING_SETTING_NAMES}
        )


class MorrisAnalysisSettings(BaseSensitivityAnalysisSettings):
    """The settings of the Morris sensitivity analysis."""

    _SAMPLING_SETTING_NAMES: ClassVar[tuple[str, ...]] = ("n_replicates", "step")

    sensitivity_algo: Literal["Morris"] = "Morris"

    n_replicates: PositiveInt = Field(
        default=5,
        description="The number of One-factor-at-a-Time trajectories, "
        "each one starting from a random point; "
        "along a trajectory, each input varies in turn, "
        "the previous ones keeping their new values. "
        "Used when ``n_samples`` is 0, "
        "as ``n_replicates`` times the number of inputs plus one samples.",
    )
    step: float = Field(
        default=0.05,
        gt=0.0,
        lt=0.5,
        description="The relative step of the trajectories in the unit hypercube.",
    )
    normalize: bool = Field(
        default=False,
        description="Whether to normalize the indices by the ranges of the outputs.",
    )


class HSICAnalysisSettings(BaseSensitivityAnalysisSettings):
    """The settings of the HSIC sensitivity analysis."""

    sensitivity_algo: Literal["HSIC"] = "HSIC"

    output_bounds: dict[str, tuple[list[float], list[float]]] = Field(
        default={},
        description="The lower and upper bounds of the outputs, "
        "as ``{name: ([lower_0, lower_1, ...], [upper_0, upper_1, ...])}``, "
        "with a bound per output component. "
        "Required by the target and conditional analyses, "
        "whose outputs are the keys of this mapping; "
        "ignored by the global analysis.",
    )
    statistic_estimator: HSICAnalysis.StatisticEstimator = Field(
        default=HSICAnalysis.StatisticEstimator.USTAT,
        description="The estimator of the HSIC statistics. "
        "The conditional analysis always uses the V-statistics.",
    )
    input_covariance_model: HSICAnalysis.CovarianceModel = Field(
        default=HSICAnalysis.CovarianceModel.GAUSSIAN,
        description="The covariance model of the estimator for the inputs.",
    )
    output_covariance_model: HSICAnalysis.CovarianceModel = Field(
        default=HSICAnalysis.CovarianceModel.GAUSSIAN,
        description="The covariance model of the estimator for the outputs.",
    )
    analysis_type: HSICAnalysis.AnalysisType = Field(
        default=HSICAnalysis.AnalysisType.GLOBAL,
        description="The type of HSIC analysis: "
        "global, target (the influence of the inputs on the outputs "
        "being within their bounds) or conditional (the influence of the inputs "
        "on the outputs, given they are within their bounds).",
    )
    seed: NonNegativeInt = Field(
        default=SEED,
        description="The seed of the random generator of the permutations.",
    )
    n_permutations: PositiveInt = Field(
        default=100,
        description="The number of permutations used to estimate the p-values.",
    )

    @model_validator(mode="after")
    def _check_output_bounds(self) -> HSICAnalysisSettings:
        """Check that the target and conditional analyses have output bounds.

        Raises:
            ValueError: When a target or conditional analysis has no output bounds.
        """
        if (
            self.analysis_type != HSICAnalysis.AnalysisType.GLOBAL
            and not self.output_bounds
        ):
            msg = (
                f"The {self.analysis_type} HSIC analysis requires output bounds "
                "('output_bounds')."
            )
            raise ValueError(msg)

        return self


class SobolAnalysisSettings(BaseSensitivityAnalysisSettings):
    """The settings of the Sobol' sensitivity analysis.

    The control variates of GEMSEO, which are models, are not supported.
    """

    _SAMPLING_SETTING_NAMES: ClassVar[tuple[str, ...]] = ("compute_second_order",)

    sensitivity_algo: Literal["Sobol"] = "Sobol"

    compute_second_order: bool = Field(
        default=True,
        description="Whether to compute the second-order indices. "
        "The DOE has then ``N(2+2d)`` samples instead of ``N(2+d)``, "
        "where ``d`` is the number of inputs (except when ``d`` is 2) "
        "and ``N`` the number of samples of the estimators: "
        "for a given ``n_samples``, "
        "``False`` gives more accurate first- and total-order indices.",
    )
    algo: SobolAnalysis.Algorithm = Field(
        default=SobolAnalysis.Algorithm.SALTELLI,
        description="The estimator of the Sobol' indices.",
    )
    confidence_level: float = Field(
        default=0.95,
        gt=0.0,
        lt=1.0,
        description="The level of the confidence intervals of the indices.",
    )
    use_asymptotic_distributions: bool = Field(
        default=True,
        description="Whether to estimate the confidence intervals "
        "of the first- and total-order indices with the asymptotic distributions; "
        "otherwise, use bootstrap.",
    )
    n_replicates: PositiveInt = Field(
        default=100,
        description="The number of bootstrap samples "
        "used to estimate the confidence intervals.",
    )


SensitivityAnalysisSettings = Annotated[
    MorrisAnalysisSettings | HSICAnalysisSettings | SobolAnalysisSettings,
    Field(discriminator="sensitivity_algo"),
]
"""The settings of a sensitivity analysis, whose class selects the analysis."""
