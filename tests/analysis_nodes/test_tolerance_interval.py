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

import pytest
from gemseo.datasets.dataset import Dataset
from gemseo.uncertainty.statistics.tolerance_interval.distribution import (
    BaseToleranceInterval,
)
from numpy import exp
from numpy import isinf
from numpy import log
from numpy.random import default_rng
from numpy.testing import assert_allclose
from scipy.stats import weibull_min

from vimseo.analysis_nodes.statistics.statistics_analysis_node import (
    StatisticsAnalysisNode,
)
from vimseo.analysis_nodes.statistics.statistics_analysis_node import StatisticsInputs
from vimseo.analysis_nodes.statistics.statistics_analysis_node import StatisticsSettings
from vimseo.analysis_nodes.statistics.tolerance_interval import _COMPUTE_BOUND
from vimseo.analysis_nodes.statistics.tolerance_interval import (
    compute_tolerance_interval,
)

Side = BaseToleranceInterval.ToleranceIntervalSide


def _execute(sample, distribution, **settings):
    """Execute a statistics analysis of a sample of the variable x."""
    return StatisticsAnalysisNode().execute(
        inputs=StatisticsInputs(
            dataset=Dataset.from_array(sample.reshape(-1, 1), variable_names=["x"])
        ),
        settings=StatisticsSettings(tested_distributions=[distribution], **settings),
    )


@pytest.mark.parametrize(
    ("size", "a_factor", "b_factor"),
    [(10, 3.981, 2.355), (18, 3.370, 1.974), (30, 3.064, 1.777), (100, 2.684, 1.527)],
)
def test_normal_basis_values(tmp_wd, size, a_factor, b_factor):
    """Check the A-value and B-value of a normal sample with the tabulated factors.

    They are the one-sided tolerance factors of the CMH-17 handbook.
    """
    sample = default_rng(0).normal(100.0, 5.0, size)
    statistics = _execute(sample, "Normal").statistics
    mean, std = sample.mean(), sample.std(ddof=1)
    assert_allclose(statistics["a_value"]["x"], [[mean - a_factor * std]], rtol=1e-4)
    assert_allclose(statistics["b_value"]["x"], [[mean - b_factor * std]], rtol=1e-4)


@pytest.mark.parametrize(
    ("distribution", "minimum_confidence"),
    [("Normal", 0.94), ("LogNormal", 0.94), ("WeibullMin", 0.91)],
)
def test_confidence(distribution, minimum_confidence):
    """Check that a B-value is below the true quantile with the requested confidence.

    The formula of the Weibull distribution is an approximation.
    """
    n_samples, size = 5000, 18
    rng = default_rng(1)
    if distribution == "WeibullMin":
        samples = rng.weibull(20.0, (300, size))
        parameters = [
            (scale, shape, 0.0)
            for shape, _, scale in (weibull_min.fit(s, floc=0.0) for s in samples)
        ]
        quantile = weibull_min.ppf(0.1, 20.0)
    else:
        samples = rng.normal(size=(n_samples, size))
        parameters = list(zip(samples.mean(1), samples.std(1, ddof=1), strict=True))
        quantile = -1.2815515655446004
        if distribution == "LogNormal":
            parameters = [(*p, 0.0) for p in parameters]
            quantile = exp(quantile)
    compute_bound = _COMPUTE_BOUND[distribution]
    bounds = [compute_bound(p, size, 0.9, 0.05, Side.LOWER) for p in parameters]
    confidence = sum(bound <= quantile for bound in bounds) / len(bounds)
    assert minimum_confidence <= confidence <= 0.965


@pytest.mark.parametrize("distribution", ["Normal", "LogNormal", "WeibullMin"])
def test_sides(tmp_wd, distribution):
    """Check that the sides of the tolerance intervals are consistent."""
    sample = exp(default_rng(2).normal(log(100.0), 0.05, 20))
    analysis = _execute(sample, distribution).analysis
    lower = compute_tolerance_interval(analysis, 0.9, side=Side.LOWER)["x"][0]
    upper = compute_tolerance_interval(analysis, 0.9, side=Side.UPPER)["x"][0]
    both = compute_tolerance_interval(analysis, 0.9)["x"][0]
    assert isinf(lower.upper)
    assert isinf(upper.lower)
    assert both.lower < lower.lower < sample.mean() < upper.upper < both.upper


@pytest.mark.parametrize("distribution", ["Uniform", "Exponential"])
def test_other_distributions(tmp_wd, distribution):
    """Check that the other distributions keep the B-value of GEMSEO."""
    sample = default_rng(3).uniform(1.0, 2.0, 20)
    result = _execute(sample, distribution)
    assert_allclose(
        result.statistics["b_value"]["x"], result.analysis.compute_b_value()["x"]
    )


def test_tolerance_interval_settings(tmp_wd):
    """Check that the settings of the analysis node drive its tolerance interval."""
    sample = default_rng(4).weibull(20.0, 20)
    result = _execute(sample, "WeibullMin", coverage=0.9, confidence=0.8)
    expected = compute_tolerance_interval(result.analysis, 0.9, 0.8)
    assert_allclose(result.statistics["tolerance_interval"]["x"], expected["x"])
