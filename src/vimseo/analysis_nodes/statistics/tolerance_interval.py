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

"""The tolerance intervals of the distributions fitted by GEMSEO.

The one-sided tolerance intervals of GEMSEO 6.3 for the ``Normal``, ``LogNormal`` and
``WeibullMin`` distributions use a Student distribution shifted by an offset, whereas
their formulae require a non-central one. The confidence of these bounds, among which the
A-value and the B-value, is then lower than the requested one: about 84% instead of 95%
for the B-value of 18 samples of a normal distribution.

This module can be removed once this is fixed in GEMSEO.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from gemseo.uncertainty.statistics.tolerance_interval.distribution import (
    BaseToleranceInterval,
)
from numpy import array
from numpy import exp
from numpy import inf
from numpy import log
from scipy.stats import nct
from scipy.stats import norm

if TYPE_CHECKING:
    from collections.abc import Sequence

    from gemseo.uncertainty.statistics.parametric_statistics import ParametricStatistics
    from numpy.typing import NDArray

_Bounds = BaseToleranceInterval.Bounds
_Side = BaseToleranceInterval.ToleranceIntervalSide


def _compute_quantile(probability: float, size: int, offset: float) -> float:
    """Compute a quantile of the non-central Student distribution, over sqrt(size).

    Args:
        probability: The probability of the quantile.
        size: The number of samples.
        offset: The non-centrality parameter, over sqrt(size).

    Returns:
        The quantile, over sqrt(size).
    """
    # The quantiles of openturns.NonCentralStudent are wrong for large samples.
    return nct.ppf(probability, size - 1, offset * size**0.5) / size**0.5


def _compute_normal_bound(
    parameters: Sequence[float], size: int, coverage: float, alpha: float, side: _Side
) -> float:
    """Compute the bound of a one-sided interval of a normal distribution."""
    mean, std = parameters
    factor = _compute_quantile(1 - alpha, size, norm.ppf(coverage))
    return mean - factor * std if side == _Side.LOWER else mean + factor * std


def _compute_lognormal_bound(
    parameters: Sequence[float], size: int, coverage: float, alpha: float, side: _Side
) -> float:
    """Compute the bound of a one-sided interval of a log-normal distribution."""
    *normal_parameters, location = parameters
    bound = _compute_normal_bound(normal_parameters, size, coverage, alpha, side)
    return exp(bound) + location


def _compute_weibull_bound(
    parameters: Sequence[float], size: int, coverage: float, alpha: float, side: _Side
) -> float:
    """Compute the bound of a one-sided interval of a Weibull distribution.

    The formula is an approximation, whose confidence is slightly lower than requested.
    """
    scale, shape, location = parameters
    if side == _Side.LOWER:
        offset, probability = -log(-log(coverage)), 1 - alpha
    else:
        offset, probability = -log(-log(1 - coverage)), alpha
    factor = _compute_quantile(probability, size, offset)
    factor *= (size / (size - 1)) ** 0.5
    return scale * exp(-factor / shape) + location


_COMPUTE_BOUND = {
    "Normal": _compute_normal_bound,
    "LogNormal": _compute_lognormal_bound,
    "WeibullMin": _compute_weibull_bound,
}
"""The functions computing the bound of a one-sided interval, by distribution."""


def compute_tolerance_interval(
    analysis: ParametricStatistics,
    coverage: float,
    confidence: float = 0.95,
    side: _Side = _Side.BOTH,
) -> dict[str, list[_Bounds]]:
    """Compute the tolerance intervals of scalar variables.

    Args:
        analysis: The statistics of the variables, with their fitted distributions.
        coverage: The minimum proportion of the population in the interval.
        confidence: The level of confidence.
        side: The side of the interval.

    Returns:
        The bounds of the tolerance interval of each variable.
    """
    intervals = analysis.compute_tolerance_interval(coverage, confidence, side)
    alpha = 1 - confidence
    size = analysis.n_samples
    for name, distribution in analysis.distributions.items():
        compute_bound = _COMPUTE_BOUND.get(distribution.name)
        if compute_bound is None:
            continue

        parameters = distribution.value.distribution.getParameter()
        lower, upper = -inf, inf
        if side == _Side.BOTH:
            if distribution.name != "WeibullMin":
                # The two-sided interval of GEMSEO does not use the Student distribution.
                continue

            args = (parameters, size, (1 + coverage) / 2, alpha / 2)
            lower = compute_bound(*args, _Side.LOWER)
            upper = compute_bound(*args, _Side.UPPER)
        elif side == _Side.LOWER:
            lower = compute_bound(parameters, size, coverage, alpha, side)
        else:
            upper = compute_bound(parameters, size, coverage, alpha, side)
        intervals[name] = [_Bounds(array([lower]), array([upper]))]
    return intervals


def compute_basis_value(
    analysis: ParametricStatistics, coverage: float
) -> dict[str, NDArray[float]]:
    """Compute the basis values of scalar variables, with a confidence of 95%.

    Args:
        analysis: The statistics of the variables, with their fitted distributions.
        coverage: The proportion of the population above the basis value,
            i.e. 0.99 for the A-value and 0.9 for the B-value.

    Returns:
        The basis value of each variable.
    """
    intervals = compute_tolerance_interval(analysis, coverage, side=_Side.LOWER)
    return {
        name: array([bounds.lower for bounds in interval])
        for name, interval in intervals.items()
    }
