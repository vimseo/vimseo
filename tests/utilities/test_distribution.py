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

import pytest

from vimseo.utilities.distribution import DistributionParameters
from vimseo.utilities.distribution import DistributionSettings
from vimseo.utilities.distribution import InterfacedDistributionSettings


@pytest.mark.parametrize(
    "settings_class",
    [DistributionSettings, DistributionParameters, InterfacedDistributionSettings],
)
def test_unknown_parameter(settings_class):
    """Check that an unknown parameter is rejected instead of being ignored."""
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        settings_class(name="Uniform", foo=1.0)


@pytest.mark.parametrize(
    "settings_class", [DistributionSettings, DistributionParameters]
)
def test_legacy_settings(settings_class):
    """Check that the settings written by the private gemseo fork are converted.

    Its ``minimum`` and ``maximum`` are the ``lower`` and ``upper`` parameters, and its
    empty ``parameters`` and its ``size`` equal to 1 are dropped.
    """
    settings = settings_class(
        name="Triangular",
        mode=40.0,
        minimum=39.2,
        maximum=40.8,
        parameters=[],
        size=1,
    )
    assert settings.lower == pytest.approx(39.2)
    assert settings.upper == pytest.approx(40.8)


def test_legacy_settings_consistent():
    """Check that a legacy name and its current name can be both given if they are
    equal."""
    settings = DistributionSettings(name="Uniform", minimum=1.0, lower=1.0)
    assert settings.lower == pytest.approx(1.0)


def test_legacy_settings_conflict():
    """Check that a legacy name and its current name with different values are
    rejected."""
    with pytest.raises(
        ValueError,
        match=re.escape(
            "The distribution parameter 'lower' is 1.0 whereas its legacy name "
            "'minimum' is 2.0."
        ),
    ):
        DistributionSettings(name="Uniform", minimum=2.0, lower=1.0)


def test_legacy_settings_with_parameters():
    """Check that non-empty ``parameters``, which define an interfaced distribution,
    are rejected."""
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        DistributionSettings(name="Normal", parameters=[1.0, 0.05])


def test_size_of_vector():
    """Check that a size other than 1 is rejected, the settings being the ones of a
    single component."""
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        DistributionSettings(name="Normal", size=3)


@pytest.mark.parametrize(
    ("name", "use_weibull_min"), [("WeibullMin", True), ("WeibullMax", False)]
)
def test_weibull_openturns_names(name, use_weibull_min):
    """Check that the OpenTURNS names of the Weibull distributions are converted."""
    settings = DistributionSettings(name=name)
    assert settings.name == "Weibull"
    assert settings.use_weibull_min is use_weibull_min
    with pytest.raises(ValueError, match="is not consistent with use_weibull_min"):
        DistributionSettings(name=name, use_weibull_min=not use_weibull_min)
