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
from pathlib import Path

import pytest
from gemseo.algos.parameter_space import ParameterSpace
from numpy import array
from numpy import inf
from numpy import maximum
from numpy import minimum
from numpy import sign
from pydantic import ValidationError

import vimseo.analysis_nodes as analysis_nodes
from vimseo.analysis_nodes.lib.space_builders import FromCenterAndCov
from vimseo.analysis_nodes.lib.space_builders import FromMinAndMax
from vimseo.analysis_nodes.lib.space_builders import FromModelCenterAndCov
from vimseo.analysis_nodes.lib.space_builders import FromModelMinAndMax
from vimseo.analysis_nodes.space.random_variable_interface import (
    add_distributions_from_dict,
)
from vimseo.analysis_nodes.space.random_variable_interface import (
    add_random_variable_interface,
)
from vimseo.analysis_nodes.space.random_variable_interface import distributions_to_dict
from vimseo.analysis_nodes.space.space_analysis_node import SpaceAnalysisNode
from vimseo.api import create_model
from vimseo.problems.mock import X1_DEFAULT_VALUE
from vimseo.utilities.distribution import DistributionSettings
from vimseo.utilities.distribution import InterfacedDistributionSettings
from vimseo.utilities.distribution_utils import check_distribution

ANALYSIS_NODE_PATH = Path(analysis_nodes.__path__[0])


@pytest.mark.parametrize(
    ("interface_type", "distribution_name", "settings"),
    [
        (
            "settings_tuple",
            "",
            InterfacedDistributionSettings(name="Normal", parameters=(1.0, 0.05)),
        ),
        (
            "settings_kwargs",
            "OTNormalDistribution",
            DistributionSettings(name="Normal", sigma=0.05, mu=1.0),
        ),
        (
            "settings_kwargs",
            "OTUniformDistribution",
            DistributionSettings(name="Uniform", lower=-1.0, upper=2.0),
        ),
        (
            "settings_kwargs",
            "OTTriangularDistribution",
            DistributionSettings(name="Triangular", lower=-1.0, upper=1.0, mode=0.0),
        ),
        (
            "settings_tuple",
            "OTWeibullDistribution",
            InterfacedDistributionSettings(
                name="WeibullMin", parameters=(1.0, 2.0, 0.0)
            ),
        ),
        (
            "settings_tuple",
            "OTExponentialDistribution",
            InterfacedDistributionSettings(name="Exponential", parameters=(1.0, 0.0)),
        ),
        (
            "settings_kwargs",
            "OTWeibullDistribution",
            DistributionSettings(name="Weibull", location=0.5, scale=1.5, shape=2.0),
        ),
        (
            "settings_kwargs",
            "OTWeibullDistribution",
            DistributionSettings(
                name="Weibull",
                location=0.5,
                scale=1.5,
                shape=2.0,
                use_weibull_min=False,
            ),
        ),
        (
            "settings_kwargs",
            "OTExponentialDistribution",
            DistributionSettings(name="Exponential", loc=0.5, rate=1.5),
        ),
        (
            "settings_kwargs",
            "OTNormalDistribution",
            DistributionSettings(
                name="Normal", sigma=0.05, mu=1.0, lower_bound=0.9, upper_bound=1.1
            ),
        ),
        (
            "settings_kwargs",
            "OTUniformDistribution",
            DistributionSettings(
                name="Uniform", lower=0.0, upper=2.0, lower_bound=0.5, upper_bound=1.5
            ),
        ),
        (
            "settings_kwargs",
            "OTTriangularDistribution",
            DistributionSettings(
                name="Triangular",
                lower=-1.0,
                upper=1.0,
                mode=0.0,
                lower_bound=-0.5,
                upper_bound=0.5,
            ),
        ),
    ],
)
def test_random_variable_interface_with_gemseo(
    tmp_wd, interface_type, distribution_name, settings
):
    """Check the instantiation of a gemseo OT distribution."""
    parameter_space = ParameterSpace()
    add_random_variable_interface(parameter_space, "x1", settings)
    # Put this logic into the check_distribution method
    if interface_type == "settings_tuple":
        check_distribution(
            parameter_space,
            "x1",
            parameters=settings.model_dump()["parameters"],
        )
    else:
        check_distribution(
            parameter_space,
            "x1",
            **settings.model_dump(),
        )


@pytest.mark.parametrize(
    ("settings", "support"),
    [
        ({"name": "Uniform", "lower": 90.0, "upper": 110.0}, (90.0, 110.0)),
        (
            {"name": "Triangular", "lower": 90.0, "mode": 95.0, "upper": 110.0},
            (90.0, 110.0),
        ),
        (
            {"name": "Weibull", "location": 90.0, "scale": 10.0, "shape": 2.0},
            (90.0, inf),
        ),
        (
            {
                "name": "Weibull",
                "location": 110.0,
                "scale": 10.0,
                "shape": 2.0,
                "use_weibull_min": False,
            },
            (-inf, 110.0),
        ),
        ({"name": "Exponential", "loc": 90.0, "rate": 0.1}, (90.0, inf)),
        ({"name": "Normal", "mu": 100.0, "sigma": 5.0}, (-inf, inf)),
    ],
)
@pytest.mark.parametrize(
    ("lower_bound", "upper_bound"),
    [(80.0, 130.0), (80.0, 105.0), (95.0, 130.0), (80.0, None)],
)
@pytest.mark.parametrize("size", [1, 2])
def test_truncation_beyond_support(settings, support, lower_bound, upper_bound, size):
    """Check that a truncation bound beyond the support of the distribution has no
    effect, whereas gemseo rejects it, and that the other one still applies."""
    parameter_space = ParameterSpace()
    add_random_variable_interface(
        parameter_space,
        "x",
        DistributionSettings(
            **settings, lower_bound=lower_bound, upper_bound=upper_bound
        ),
        size=size,
    )
    marginals = parameter_space.distributions["x"].marginals
    assert len(marginals) == size
    for marginal in marginals:
        assert marginal.math_lower_bound == max(lower_bound, support[0])
        assert marginal.math_upper_bound == min(
            inf if upper_bound is None else upper_bound, support[1]
        )
        # The settings are kept as given.
        assert marginal.vimseo_settings.lower_bound == lower_bound
        assert marginal.vimseo_settings.upper_bound == upper_bound


@pytest.mark.parametrize(
    "settings",
    [
        {"name": "Uniform", "lower": 90.0, "upper": 110.0},
        {"name": "Triangular", "lower": 90.0, "mode": 95.0, "upper": 110.0},
        {"name": "Weibull", "location": 90.0, "scale": 10.0, "shape": 2.0},
        {"name": "Exponential", "loc": 90.0, "rate": 0.1},
        {"name": "Normal", "mu": 100.0, "sigma": 5.0},
    ],
)
def test_default_bounds_do_not_truncate(settings):
    """Check that the default bounds of a material property do not modify the
    distribution."""
    marginals = []
    for bounds in ({}, {"lower_bound": -1e12, "upper_bound": 1e12}):
        parameter_space = ParameterSpace()
        add_random_variable_interface(
            parameter_space, "x", DistributionSettings(**settings, **bounds)
        )
        marginals.append(parameter_space.distributions["x"].marginals[0])
    assert marginals[1].mean == pytest.approx(marginals[0].mean)
    assert marginals[1].standard_deviation == pytest.approx(
        marginals[0].standard_deviation
    )


@pytest.mark.parametrize("name", ["Weibull", "WeibullMin", "WeibullMax"])
@pytest.mark.parametrize("size", [1, 2])
def test_weibull(name, size):
    """Check the OpenTURNS distribution built from a Weibull distribution, which is
    described again in the same way."""
    use_weibull_min = name != "WeibullMax"
    parameter_space = ParameterSpace()
    add_random_variable_interface(
        parameter_space,
        "x",
        DistributionSettings(name=name, location=1.0, scale=2.0, shape=3.0),
        size=size,
    )
    rebuilt_space = ParameterSpace()
    add_distributions_from_dict(rebuilt_space, distributions_to_dict(parameter_space))
    for space in (parameter_space, rebuilt_space):
        marginals = space.distributions["x"].marginals
        assert len(marginals) == size
        for marginal in marginals:
            assert marginal.vimseo_settings.name == "Weibull"
            assert marginal.vimseo_settings.use_weibull_min is use_weibull_min
            assert (
                marginal.distribution.getImplementation().getClassName()
                if hasattr(marginal.distribution, "getImplementation")
                else marginal.distribution.getClassName()
            ) == ("WeibullMin" if use_weibull_min else "WeibullMax")
            assert list(marginal.distribution.getParameter()) == [2.0, 3.0, 1.0]


def test_truncation_beyond_support_per_component():
    """Check that the truncation bounds of a vector are handled per component."""
    parameter_space = ParameterSpace()
    add_random_variable_interface(
        parameter_space,
        "x",
        DistributionSettings(
            name="Uniform",
            lower=[90.0, 0.0],
            upper=[110.0, 1.0],
            lower_bound=[80.0, 0.5],
            upper_bound=[105.0, 2.0],
        ),
        size=2,
    )
    marginals = parameter_space.distributions["x"].marginals
    assert [marginal.math_lower_bound for marginal in marginals] == [90.0, 0.5]
    assert [marginal.math_upper_bound for marginal in marginals] == [105.0, 1.0]


@pytest.mark.parametrize("bounds", [(120.0, 130.0), (70.0, 80.0)])
def test_truncation_outside_support(bounds):
    """Check that a truncation interval disjoint from the support is still rejected."""
    with pytest.raises(ValueError, match="truncation bound"):
        add_random_variable_interface(
            ParameterSpace(),
            "x",
            DistributionSettings(
                name="Uniform",
                lower=90.0,
                upper=110.0,
                lower_bound=bounds[0],
                upper_bound=bounds[1],
            ),
        )


def test_interfaced_distribution_settings_reject_vector_size():
    """An ``InterfacedDistributionSettings`` only handles scalar variables."""
    parameter_space = ParameterSpace()
    settings = InterfacedDistributionSettings(name="Normal", parameters=(1.0, 0.05))

    with pytest.raises(ValueError, match="Only scalars are handled"):
        add_random_variable_interface(parameter_space, "x1", settings, size=2)


@pytest.mark.parametrize(
    "distribution_name",
    [
        "OTNormalDistribution",
    ],
)
def test_unavailable_distributions(tmp_wd, distribution_name):
    """Check that a space of parameters can be created from minimum and maximum
    values."""
    variable_name = "E"
    space_analysis_node = SpaceAnalysisNode()
    minimum_values = {variable_name: -1.0}
    maximum_values = {variable_name: 1.0}

    msg = (
        f"Distribution name {distribution_name} must be in "
        f"('OTUniformDistribution', 'OTTriangularDistribution')"
    )
    with pytest.raises(ValueError, match=re.escape(msg)):
        space_analysis_node.execute(
            distribution_name=distribution_name,
            space_builder_name="FromMinAndMax",
            minimum_values=minimum_values,
            maximum_values=maximum_values,
        )


ALL_AVAILABLE_DISTRIBUTIONS = (
    "OTUniformDistribution",
    "OTTriangularDistribution",
    "OTNormalDistribution",
    "OTWeibullDistribution",
    "OTExponentialDistribution",
)
AVAILABLE_DISTRIBUTIONS_MIN_AND_MAX = (
    "OTUniformDistribution",
    "OTTriangularDistribution",
)


@pytest.mark.parametrize(
    ("space_builder", "expected_available_distribution"),
    [
        (FromCenterAndCov(), ALL_AVAILABLE_DISTRIBUTIONS),
        (FromMinAndMax(), AVAILABLE_DISTRIBUTIONS_MIN_AND_MAX),
        (FromModelCenterAndCov(), ALL_AVAILABLE_DISTRIBUTIONS),
        (FromModelMinAndMax(), AVAILABLE_DISTRIBUTIONS_MIN_AND_MAX),
    ],
)
def test_available_distributions(
    tmp_wd, space_builder, expected_available_distribution
):
    """Check the available distributions of the SpaceBuilder."""
    assert set(space_builder.get_available_distributions()) == set(
        expected_available_distribution
    )


@pytest.mark.parametrize(
    ("distribution_name", "center", "expected_minimum", "expected_maximum"),
    [
        ("OTUniformDistribution", 0.5, 0.475, 0.525),
        ("OTNormalDistribution", 0.5, None, None),
        ("OTTriangularDistribution", 0.5, 0.475, 0.525),
        ("OTTriangularDistribution", -0.5, -0.525, -0.475),
    ],
)
def test_update_from_center_and_cov(
    tmp_wd, distribution_name, center, expected_minimum, expected_maximum
):
    """Check that a space of parameters can be created from center values and a
    coefficient of variation around these values."""
    space_analysis_node = SpaceAnalysisNode()
    center_values = {"force_relative_location": center}
    cov = 0.05
    space_analysis_node.execute(
        distribution_name=distribution_name,
        space_builder_name="FromCenterAndCov",
        center_values=center_values,
        cov=cov,
    )
    name = "force_relative_location"
    if distribution_name == "OTUniformDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            name,
            lower=expected_minimum,
            upper=expected_maximum,
            lower_bound=None,
            upper_bound=None,
        )
    elif distribution_name == "OTNormalDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            name,
            mu=center,
            sigma=abs(cov * center),
            lower_bound=expected_minimum,
            upper_bound=expected_maximum,
        )
    elif distribution_name == "OTTriangularDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            name,
            mode=center,
            lower=expected_minimum,
            upper=expected_maximum,
        )


@pytest.mark.parametrize(
    "distribution_name", ["OTWeibullDistribution", "OTExponentialDistribution"]
)
@pytest.mark.parametrize("center", [100.0, -100.0, 1e-3])
@pytest.mark.parametrize("cov", [1e-3, 0.05, 1.0, 2.0])
def test_mean_and_cov(tmp_wd, distribution_name, center, cov):
    """Check that the center and the coefficient of variation are the ones of a Weibull
    or exponential distribution."""
    space_analysis_node = SpaceAnalysisNode()
    space_analysis_node.execute(
        distribution_name=distribution_name,
        space_builder_name="FromCenterAndCov",
        center_values={"x": center},
        cov=cov,
    )
    marginal = space_analysis_node.parameter_space.distributions["x"].marginals[0]
    assert marginal.mean == pytest.approx(center)
    assert marginal.standard_deviation == pytest.approx(abs(cov * center))
    if distribution_name == "OTWeibullDistribution":
        # The variable keeps the sign of its center.
        support = (0.0, inf) if center > 0 else (-inf, 0.0)
        assert (marginal.math_lower_bound, marginal.math_upper_bound) == support


@pytest.mark.parametrize(
    "distribution_name", ["OTWeibullDistribution", "OTExponentialDistribution"]
)
def test_mean_and_cov_of_vector(tmp_wd, distribution_name):
    """Check a Weibull or exponential distribution of a vector whose components have
    different signs."""
    model = create_model("MockModelPersistent", "LC1")
    center = array([100.0, -50.0, 2.0])
    model.default_input_data["x3"] = center
    space_analysis_node = SpaceAnalysisNode()
    space_analysis_node.execute(
        distribution_name=distribution_name,
        space_builder_name="FromModelCenterAndCov",
        model=model,
        variable_names=["x3"],
        cov=0.05,
        truncate_to_model_bounds=False,
    )
    marginals = space_analysis_node.parameter_space.distributions["x3"].marginals
    assert [marginal.mean for marginal in marginals] == pytest.approx(center.tolist())
    assert [marginal.standard_deviation for marginal in marginals] == pytest.approx(
        abs(0.05 * center).tolist()
    )


@pytest.mark.parametrize(
    "distribution_name", ["OTWeibullDistribution", "OTExponentialDistribution"]
)
@pytest.mark.parametrize("truncate", [True, False])
def test_mean_and_cov_from_model(tmp_wd, distribution_name, truncate):
    """Check that a Weibull or exponential distribution is built from a model, and
    truncated to its bounds."""
    model = create_model("BendingTestAnalytical", "Cantilever")
    name = "young_modulus"
    space_analysis_node = SpaceAnalysisNode()
    space_analysis_node.execute(
        inputs=space_analysis_node._INPUTS(model=model),
        settings=space_analysis_node._SETTINGS(
            distribution_name=distribution_name,
            space_builder_name="FromModelCenterAndCov",
            variable_names=[name],
            cov=0.05,
            truncate_to_model_bounds=truncate,
        ),
    )
    marginal = space_analysis_node.parameter_space.distributions[name].marginals[0]
    if truncate:
        assert marginal.math_lower_bound >= model.lower_bounds[name]
        assert marginal.math_upper_bound <= model.upper_bounds[name]
    else:
        assert marginal.mean == pytest.approx(model.default_input_data[name].item())


@pytest.mark.parametrize(
    ("distribution_name", "center", "lb", "ub"),
    [
        ("OTUniformDistribution", 0.5, None, None),
        ("OTUniformDistribution", 0.5, 0.48, 0.5),
        ("OTTriangularDistribution", 0.5, None, None),
        ("OTTriangularDistribution", 0.5, 0.48, 0.5),
        ("OTNormalDistribution", 0.5, 0.48, 0.5),
        # A bound equal to 0.0 is kept (issue #167).
        ("OTNormalDistribution", 0.5, 0.0, None),
        ("OTNormalDistribution", -0.5, None, 0.0),
    ],
)
def test_update_from_center_and_cov_with_truncation(
    tmp_wd,
    distribution_name,
    center,
    lb,
    ub,
):
    """Check that distributions defined from center values and a coefficient of variation
    are truncated according to specified minimum and maximum values."""
    space_analysis_node = SpaceAnalysisNode()
    name = "force_relative_location"
    center_values = {name: center}
    lower_bounds = {name: lb} if lb is not None else None
    upper_bounds = {name: ub} if ub is not None else None
    cov = 0.05

    expected_minimum = center * (1 - sign(center) * cov)
    expected_maximum = center * (1 + sign(center) * cov)
    space_analysis_node.execute(
        distribution_name=distribution_name,
        space_builder_name="FromCenterAndCov",
        center_values=center_values,
        cov=cov,
        lower_bounds=lower_bounds,
        upper_bounds=upper_bounds,
    )
    if distribution_name == "OTUniformDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            name,
            lower=expected_minimum,
            upper=expected_maximum,
            lower_bound=lb,
            upper_bound=ub,
        )
    elif distribution_name == "OTNormalDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            name,
            mu=center,
            sigma=abs(cov * center),
            lower_bound=lb,
            upper_bound=ub,
        )
    elif distribution_name == "OTTriangularDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            name,
            mode=center,
            lower=expected_minimum,
            upper=expected_maximum,
            lower_bound=lb,
            upper_bound=ub,
        )


@pytest.mark.parametrize(
    (
        "distribution_name",
        "minimum",
        "maximum",
        "center",
        "expected_mode",
        "center_expression",
    ),
    [
        ("OTUniformDistribution", -1.0, 2.0, 0.5, None, ""),
        ("OTTriangularDistribution", -1.0, 2.0, None, 0.5, ""),
    ],
)
def test_update_from_min_and_max(
    tmp_wd,
    distribution_name,
    minimum,
    maximum,
    center,
    expected_mode,
    center_expression,
):
    """Check that a space of parameters can be created from minimum and maximum
    values."""
    variable_name = "young_modulus"
    space_analysis_node = SpaceAnalysisNode()
    minimum_values = {variable_name: minimum}
    maximum_values = {variable_name: maximum}
    space_analysis_node.execute(
        distribution_name=distribution_name,
        space_builder_name="FromMinAndMax",
        minimum_values=minimum_values,
        maximum_values=maximum_values,
        center_value_expr=center_expression,
    )
    assert {variable_name} == set(space_analysis_node.parameter_space.variable_names)
    if distribution_name == "OTUniformDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            lower=minimum,
            upper=maximum,
            lower_bound=None,
            upper_bound=None,
        )
    elif distribution_name == "OTTriangularDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            mode=expected_mode,
            lower=minimum,
            upper=maximum,
        )


def test_update_from_min_and_max_triangular_mode_at_bound(tmp_wd):
    """A triangular mode exactly at a bound is now rejected by stock gemseo.

    Stock gemseo (>=6.2) validates ``OTTriangularDistribution_Settings`` with a
    strict ``minimum < mode < maximum``, unlike the private gemseo fork this used
    to depend on, which had no such validator. Raw OpenTURNS itself still accepts
    a degenerate triangle (``ot.Triangular(-1.0, -1.0, 2.0)`` builds fine), so this
    is a gemseo-level tightening, not a mathematical necessity; documented here
    rather than worked around.
    """
    space_analysis_node = SpaceAnalysisNode()
    with pytest.raises(ValidationError, match="minimum < mode < maximum"):
        space_analysis_node.execute(
            distribution_name="OTTriangularDistribution",
            space_builder_name="FromMinAndMax",
            minimum_values={"young_modulus": -1.0},
            maximum_values={"young_modulus": 2.0},
            center_value_expr="mini",
        )


def test_wrong_min_and_max_values(tmp_wd):
    """Check that a space of parameters can be created from minimum and maximum
    values."""
    space_analysis_node = SpaceAnalysisNode()
    minimum_values = {"young_modulus": -1.0, "relative_load_location": -1.0}
    maximum_values = {"relative_load_location": -1.0}
    msg = (
        "Variable names for minimum dict_keys(['young_modulus', 'relative_load_location']) "
        "and maximum dict_keys(['relative_load_location']) must be the same."
    )
    with pytest.raises(ValueError, match=re.escape(msg)):
        space_analysis_node.execute(
            distribution_name="OTUniformDistribution",
            space_builder_name="FromMinAndMax",
            minimum_values=minimum_values,
            maximum_values=maximum_values,
        )


# TODO test for use_default_values_as_center = True
@pytest.mark.parametrize(
    ("distribution_name", "use_default_values_as_center", "expected_mode"),
    [
        ("OTUniformDistribution", False, None),
        # model range for x1 is [-1.0, 1.5], so the mid point is 0.25
        ("OTTriangularDistribution", False, 0.25),
        ("OTTriangularDistribution", True, X1_DEFAULT_VALUE),
    ],
)
def test_update_from_model_min_and_max(
    tmp_wd, distribution_name, use_default_values_as_center, expected_mode
):
    """Check that a space of parameters can be created from the minimum and maximum
    bounds of a model."""
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    space_analysis_node = SpaceAnalysisNode()
    variable_name = "x1"
    space_analysis_node.execute(
        distribution_name=distribution_name,
        space_builder_name="FromModelMinAndMax",
        model=model,
        variable_names=[variable_name],
        use_default_values_as_center=use_default_values_as_center,
    )
    assert {variable_name} == set(space_analysis_node.parameter_space.variable_names)
    expected_minimum = model.lower_bounds[variable_name]
    expected_maximum = model.upper_bounds[variable_name]
    if distribution_name == "OTUniformDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            lower=expected_minimum,
            upper=expected_maximum,
            lower_bound=None,
            upper_bound=None,
        )
    elif distribution_name == "OTTriangularDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            mode=expected_mode,
            lower=expected_minimum,
            upper=expected_maximum,
        )


@pytest.mark.parametrize(
    (
        "distribution_name",
        "expected_lb",
        "expected_ub",
        "cov",
        "use_default_values_as_center",
    ),
    [
        ("OTUniformDistribution", None, None, 0.05, True),
        (
            "OTNormalDistribution",
            None,
            None,
            0.05,
            True,
        ),
        ("OTTriangularDistribution", None, None, 0.05, True),
        ("OTTriangularDistribution", None, None, 0.05, False),
        ("OTTriangularDistribution", -1.0, 1.5, 10.0, False),
    ],
)
def test_update_from_model_center_and_cov(
    tmp_wd,
    distribution_name,
    expected_lb,
    expected_ub,
    cov,
    use_default_values_as_center,
):
    """Check that a space of parameters can be created from the default or center values
    of a model and a coefficient of variation around these values."""
    space_analysis_node = SpaceAnalysisNode()
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    variable_name = "x1"
    space_analysis_node.execute(
        distribution_name=distribution_name,
        space_builder_name="FromModelCenterAndCov",
        model=model,
        variable_names=[variable_name],
        use_default_values_as_center=use_default_values_as_center,
        cov=cov,
        truncate_to_model_bounds=False,
    )
    if use_default_values_as_center:
        center = model.default_input_data[variable_name][0]
    else:
        center = 0.5 * (
            model.lower_bounds[variable_name] + model.upper_bounds[variable_name]
        )
    expected_minimum = center * (1 - sign(center) * cov)
    expected_maximum = center * (1 + sign(center) * cov)

    if distribution_name == "OTUniformDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            lower=expected_minimum,
            upper=expected_maximum,
            lower_bound=None,
            upper_bound=None,
        )
    elif distribution_name == "OTNormalDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            mu=center,
            sigma=abs(cov * center),
            lower_bound=None,
            upper_bound=None,
        )
    elif distribution_name == "OTTriangularDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            mode=center,
            lower=expected_minimum,
            upper=expected_maximum,
        )


@pytest.mark.parametrize(
    (
        "distribution_name",
        "expected_lb",
        "expected_ub",
        "cov",
        "use_default_values_as_center",
    ),
    [
        ("OTUniformDistribution", None, None, 0.05, True),
        (
            "OTNormalDistribution",
            None,
            None,
            0.05,
            True,
        ),
        ("OTTriangularDistribution", None, None, 0.05, True),
    ],
)
def test_update_vector_from_model_center_and_cov(
    tmp_wd,
    distribution_name,
    expected_lb,
    expected_ub,
    cov,
    use_default_values_as_center,
):
    """Check that a space of parameters can be created from the default or center values
    of a model and a coefficient of variation around these values."""
    space_analysis_node = SpaceAnalysisNode()
    model = create_model("MockModelPersistent", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    variable_name = "x3"
    space_analysis_node.execute(
        distribution_name=distribution_name,
        space_builder_name="FromModelCenterAndCov",
        model=model,
        variable_names=[variable_name],
        use_default_values_as_center=use_default_values_as_center,
        cov=cov,
        truncate_to_model_bounds=False,
    )
    if use_default_values_as_center:
        center = model.default_input_data[variable_name]
    else:
        center = 0.5 * (
            model.lower_bounds[variable_name] + model.upper_bounds[variable_name]
        )
    expected_minimum = center * (1 - sign(center) * cov)
    expected_maximum = center * (1 + sign(center) * cov)

    if distribution_name == "OTUniformDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            lower=expected_minimum,
            upper=expected_maximum,
            lower_bound=None,
            upper_bound=None,
        )
    elif distribution_name == "OTNormalDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            mu=center,
            sigma=abs(cov * center),
            lower_bound=None,
            upper_bound=None,
        )
    elif distribution_name == "OTTriangularDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            mode=center,
            lower=expected_minimum,
            upper=expected_maximum,
        )


@pytest.mark.parametrize("cov", [0.05, 100.0])
@pytest.mark.parametrize(
    "distribution_name",
    [
        "OTUniformDistribution",
        "OTTriangularDistribution",
        "OTNormalDistribution",
    ],
)
def test_update_from_model_center_and_cov_with_truncation(
    tmp_wd,
    cov,
    distribution_name,
):
    """Check that a space of parameters can be created from the default or center values
    of a model and a coefficient of variation, and that the distributions are truncated
    according to the model input bounds."""
    space_analysis_node = SpaceAnalysisNode()
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    variable_name = "x1"
    space_analysis_node.execute(
        distribution_name=distribution_name,
        space_builder_name="FromModelCenterAndCov",
        model=model,
        variable_names=[variable_name],
        use_default_values_as_center=True,
        cov=cov,
        truncate_to_model_bounds=True,
    )
    center = model.default_input_data[variable_name]
    minimum = center * (1 - sign(center) * cov)
    maximum = center * (1 + sign(center) * cov)

    if distribution_name == "OTUniformDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            lower=minimum,
            upper=maximum,
            lower_bound=max(model.lower_bounds[variable_name], minimum),
            upper_bound=min(model.upper_bounds[variable_name], maximum),
        )
    elif distribution_name == "OTNormalDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            mu=center,
            sigma=abs(cov * center),
            lower_bound=model.lower_bounds[variable_name],
            upper_bound=model.upper_bounds[variable_name],
        )
    elif distribution_name == "OTTriangularDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            mode=center,
            lower=minimum,
            upper=maximum,
            lower_bound=max(model.lower_bounds[variable_name], minimum),
            upper_bound=min(model.upper_bounds[variable_name], maximum),
        )


@pytest.mark.parametrize("cov", [0.05, 100.0])
@pytest.mark.parametrize(
    "distribution_name",
    [
        "OTUniformDistribution",
        "OTTriangularDistribution",
        "OTNormalDistribution",
    ],
)
def test_update_vector_from_model_center_and_cov_with_truncation(
    tmp_wd,
    cov,
    distribution_name,
):
    """A vector variable can be truncated to the model bounds component by component.

    Regression test: with a vector input and truncation on, the builder used
    Python's builtin ``max``/``min`` on the per-component bound arrays and raised
    "truth value of an array ... is ambiguous". Even past that, the vector path
    dropped the truncation bounds entirely. Both are checked here, exercising a
    bound that mixes model-bound and distribution-derived winners per component.
    """
    space_analysis_node = SpaceAnalysisNode()
    model = create_model("MockModelPersistent", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    variable_name = "x3"
    # x3 has no model bounds by default; inject finite per-component bounds so the
    # truncation branch is actually exercised, as a real vector input (a layup)
    # with bounds would be. Chosen so that at cov=0.05 the model bound wins on some
    # components and the distribution min/max on others.
    model.lower_bounds[variable_name] = array([0.98, 1.0, 2.90])
    model.upper_bounds[variable_name] = array([1.02, 2.2, 3.10])
    space_analysis_node.execute(
        distribution_name=distribution_name,
        space_builder_name="FromModelCenterAndCov",
        model=model,
        variable_names=[variable_name],
        use_default_values_as_center=True,
        cov=cov,
        truncate_to_model_bounds=True,
    )
    center = model.default_input_data[variable_name]
    expected_minimum = center * (1 - sign(center) * cov)
    expected_maximum = center * (1 + sign(center) * cov)
    model_lower = model.lower_bounds[variable_name]
    model_upper = model.upper_bounds[variable_name]

    if distribution_name == "OTNormalDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            mu=center,
            sigma=abs(cov * center),
            lower_bound=model_lower,
            upper_bound=model_upper,
        )
    elif distribution_name == "OTUniformDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            lower=expected_minimum,
            upper=expected_maximum,
            lower_bound=maximum(model_lower, expected_minimum),
            upper_bound=minimum(model_upper, expected_maximum),
        )
    elif distribution_name == "OTTriangularDistribution":
        check_distribution(
            space_analysis_node.parameter_space,
            variable_name,
            mode=center,
            lower=expected_minimum,
            upper=expected_maximum,
            lower_bound=maximum(model_lower, expected_minimum),
            upper_bound=minimum(model_upper, expected_maximum),
        )


def test_update_from_non_empty_space(tmp_wd):
    space_analysis_node = SpaceAnalysisNode()
    model = create_model("MockModel", "LC1")
    model.EXTRA_INPUT_GRAMMAR_CHECK = True
    cov = 0.05
    space_analysis_node.execute(
        distribution_name="OTTriangularDistribution",
        space_builder_name="FromModelCenterAndCov",
        variable_names=["x1"],
        model=model,
        use_default_values_as_center=True,
        cov=cov,
        truncate_to_model_bounds=False,
    )
    center = model.default_input_data["x1"][0]
    check_distribution(
        space_analysis_node.parameter_space,
        "x1",
        lower=center * (1 - sign(center) * cov),
        upper=center * (1 + sign(center) * cov),
        mode=center,
    )
    cov = 0.07
    space_analysis_node.execute(
        distribution_name="OTTriangularDistribution",
        space_builder_name="FromModelCenterAndCov",
        variable_names=["x1"],
        model=model,
        use_default_values_as_center=True,
        cov=cov,
    )
    check_distribution(
        space_analysis_node.parameter_space,
        "x1",
        lower=center * (1 - sign(center) * cov),
        upper=center * (1 + sign(center) * cov),
        mode=center,
    )


def test_variable_name_order(tmp_wd):
    """Check that the order of the variables in the parameter space is reproducible."""
    for _i in range(10):
        space_analysis_node = SpaceAnalysisNode()
        space_analysis_node.execute(
            distribution_name="OTTriangularDistribution",
            space_builder_name="FromMinAndMax",
            minimum_values={
                "length": 200.0,
                "width": 5.0,
                "height": 5.0,
                "imposed_displacement": 0.0,
                "relative_load_location": 0.1,
            },
            maximum_values={
                "length": 1000.0,
                "width": 50.0,
                "height": 50.0,
                "imposed_displacement": 20.0,
                "relative_load_location": 1.0,
            },
        )
        assert space_analysis_node.parameter_space.variable_names == [
            "length",
            "width",
            "height",
            "imposed_displacement",
            "relative_load_location",
        ]


def test_grammar_names(tmp_wd):
    """Check that the property ``grammar_names`` returns the grammar names."""
    assert FromCenterAndCov().grammar_names == [
        "center_values",
        "cov",
        "lower_bounds",
        "upper_bounds",
    ]
    builder = FromMinAndMax()
    assert builder.grammar_names == list(builder._grammar.names)


def test_an_execution_does_not_modify_the_previous_space(tmp_wd):
    """Check that an execution adds to a copy of the previous space (#117)."""
    space_analysis_node = SpaceAnalysisNode()
    model = create_model("MockModel", "LC1")
    options = {
        "distribution_name": "OTTriangularDistribution",
        "space_builder_name": "FromModelCenterAndCov",
        "model": model,
        "use_default_values_as_center": True,
        "cov": 0.05,
        "truncate_to_model_bounds": False,
    }
    first = space_analysis_node.execute(variable_names=["x1"], **options)
    second = space_analysis_node.execute(variable_names=["x1_no_bounds"], **options)

    assert first.parameter_space.variable_names == ["x1"]
    assert second.parameter_space.variable_names == ["x1", "x1_no_bounds"]
    assert second.parameter_space is not first.parameter_space
