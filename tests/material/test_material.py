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

import json
from math import gamma
from pathlib import Path

import pytest
from gemseo.algos.parameter_space import ParameterSpace
from gemseo.core.grammars.json_grammar import JSONGrammar

from vimseo.analysis_nodes.space.random_variable_interface import (
    add_random_variable_interface,
)
from vimseo.io.space_io import SpaceAnalysisNodeFileIO
from vimseo.material.material import Material
from vimseo.material.material import create_material_from_legacy_grammar
from vimseo.material.material_property import MaterialProperty
from vimseo.material.material_relation import MaterialRelation
from vimseo.material.metadata import MaterialMetadata
from vimseo.material.test_references import MATERIAL_TEST_REFERENCES
from vimseo.material_lib import MATERIAL_LIB_DIR
from vimseo.utilities.distribution import DistributionParameters
from vimseo.utilities.distribution import InterfacedDistributionSettings
from vimseo.utilities.distribution_utils import check_distribution


@pytest.mark.parametrize(
    "metadata",
    [
        None,
        MaterialMetadata(misc={"foo1": "bar", "foo2": 1.0, "foo3": [1.0, 2.0]}),
    ],
)
@pytest.mark.parametrize(
    "distribution",
    [
        DistributionParameters(name="Normal", mu=1e5, sigma=1e2),
    ],
)
def test_material_relation(tmp_wd, metadata, distribution):
    """Check that a material relation can be exported to json file and loaded from a json
    file."""
    prop = MaterialProperty(
        name="young_modulus",
        value=1e5,
        lower_bound=9e4,
        upper_bound=1.1e5,
        distribution=distribution,
    )
    if metadata:
        mat_rel_1 = MaterialRelation(
            tag="Ta6v_v1",
            name="Ta6v",
            metadata=metadata,
            properties=[prop],
        )
    else:
        mat_rel_1 = MaterialRelation(
            tag="Ta6v_v1",
            name="Ta6v",
            properties=[prop],
        )
    # Override datetime to be able to compare the two material relations.
    mat_rel_1.metadata.generic["datetime"] = ""
    file_name = "mat_rel_1.json"
    mat_rel_1.to_json(file_name=file_name)
    mat_rel_loaded = MaterialRelation.from_json(file_name)
    mat_rel_loaded.metadata.generic["datetime"] = ""
    assert str(mat_rel_1) == str(mat_rel_loaded)


def test_material(tmp_wd):
    """Check that a material can be serialized to a JSON file and reloaded, and that the
    serialized distribution (including truncation bounds) matches what was declared."""
    mat_rel_1 = MaterialRelation(
        tag="Ta6v_v1",
        name="Ta6v_elastic_iso",
        properties=[
            MaterialProperty(
                name="young_modulus",
                value=2.1e5,
                lower_bound=1.9e5,
                upper_bound=2.3e5,
                distribution=DistributionParameters(name="Normal", mu=2.1e5, sigma=1e2),
            ),
            MaterialProperty(
                name="nu_p",
                value=0.3,
                distribution=DistributionParameters(name="Normal", mu=0.3, sigma=0.02),
            ),
        ],
    )
    material = Material(name="Ta6v", material_relations=[mat_rel_1])

    assert [prop.name for prop in material.properties] == ["young_modulus", "nu_p"]

    file_name = "material.json"
    material.to_json(file_name=file_name)

    with Path(file_name).open() as f:
        serialized = json.load(f)
    young_modulus_distribution = serialized["material_relations"][0]["properties"][0][
        "distribution"
    ]
    assert young_modulus_distribution["name"] == "Normal"
    assert young_modulus_distribution["mu"] == 2.1e5  # ruff: ignore[float-equality-comparison]
    assert young_modulus_distribution["sigma"] == 1e2  # ruff: ignore[float-equality-comparison]
    assert young_modulus_distribution["lower_bound"] == 1.9e5  # ruff: ignore[float-equality-comparison]
    assert young_modulus_distribution["upper_bound"] == 2.3e5  # ruff: ignore[float-equality-comparison]

    material_loaded = Material.from_json(file_name)

    assert material == material_loaded
    assert material.get_values_as_dict() == material_loaded.get_values_as_dict()

    legacy_schema = material_loaded.to_legacy_json_schema(write=True)

    ref_legacy_grammar = JSONGrammar("ref_legacy_material")
    ref_legacy_grammar.update_from_file(
        MATERIAL_TEST_REFERENCES / "Ta6v_legacy_grammar.json"
    )

    assert ref_legacy_grammar.schema["properties"] == legacy_schema["properties"]


def test_uncertain_variables():
    """Check that a material with uncertain properties can return its property names,
    can be exported as a parameter space, and that the property's bounds truncate the
    resulting distribution."""
    mat_rel_1 = MaterialRelation(
        tag="Ta6v_v1",
        name="Ta6v_elastic_iso",
        properties=[
            MaterialProperty(
                name="young_modulus",
                value=2.1e5,
                lower_bound=1.9e5,
                upper_bound=2.3e5,
                distribution=DistributionParameters(name="Normal", mu=2.1e5, sigma=1e2),
            ),
            MaterialProperty(
                name="nu_p",
                value=0.3,
            ),
        ],
    )
    material = Material(name="Ta6v", material_relations=[mat_rel_1])
    assert material.uncertain_variables == ["young_modulus"]

    parameter_space = material.to_parameter_space()
    assert parameter_space.variable_names == ["young_modulus"]
    check_distribution(
        parameter_space,
        "young_modulus",
        mu=2.1e5,
        sigma=1e2,
        lower_bound=1.9e5,
        upper_bound=2.3e5,
    )


def test_update_from_parameter_space():
    """Check that a stochastic material can be defined from a parameter space."""
    material = Material.from_json(MATERIAL_LIB_DIR / "Mock.json")
    parameter_space = (
        SpaceAnalysisNodeFileIO()
        .read(MATERIAL_TEST_REFERENCES / "Mock_E1_distribution.json")
        .parameter_space
    )
    material.update_from_parameter_space(parameter_space)
    assert material.name_to_property["E1"].distribution == DistributionParameters(
        **parameter_space.distributions["E1"].marginals[0].vimseo_settings.model_dump()
    )


def test_update_deterministic_material():
    """Check that a deterministic values of a material can updated."""
    material = Material.from_json(MATERIAL_LIB_DIR / "Mock.json")
    print(material)
    assert material.get_values_as_dict()["E1"] == 1.5e5  # ruff: ignore[float-equality-comparison]
    new_e1 = 1.4e5
    material.update_from_dict({"E1": new_e1})
    assert material.get_values_as_dict()["E1"] == new_e1  # ruff: ignore[float-equality-comparison]


def test_update_stochastic_material():
    """Check that a stochastic material property can be updated to a new value."""
    material = Material.from_json(MATERIAL_LIB_DIR / "Ta6v.json")
    prop = material.get_property("Ta6v_elastic_iso", "young_modulus")
    mu = prop.distribution.mu
    sigma = prop.distribution.sigma
    new_value = 2.2e5
    material.update_from_dict({"young_modulus": new_value})
    # TODO add a get_property()
    assert prop.name == "young_modulus"
    assert prop.value == new_value
    assert prop.distribution.name == "Normal"
    assert prop.distribution.mu == new_value
    assert prop.distribution.sigma == pytest.approx(sigma * new_value / mu)


def test_get_property_unknown_relation_raises():
    """Getting a property from an unknown material relation raises."""
    material = Material.from_json(MATERIAL_LIB_DIR / "Ta6v.json")
    with pytest.raises(ValueError, match="No material relation"):
        material.get_property("UnknownRelation", "young_modulus")


def test_get_property_unknown_property_raises():
    """Getting an unknown property from a known relation raises."""
    material = Material.from_json(MATERIAL_LIB_DIR / "Ta6v.json")
    with pytest.raises(ValueError, match="No material property"):
        material.get_property("Ta6v_elastic_iso", "unknown_property")


def test_to_json_schema(tmp_wd):
    """A material can be exported as a JSON schema file."""
    material = Material.from_json(MATERIAL_LIB_DIR / "Ta6v.json")
    material.to_json_schema()
    schema_file = Path(f"{material.name}_grammar.json")
    assert schema_file.is_file()

    schema = json.loads(schema_file.read_text())
    # ``model_json_schema()`` returns a fresh dict on every call (unlike the pydantic
    # version this test was written against, which cached and returned the same dict,
    # so a previous stamping happened to leak into it); stamp a fresh one here to
    # compare like for like instead of relying on that incidental caching behavior.
    assert schema == material._stamp_grammar_name(material.model_json_schema())


def test_update_uniform_distribution_keeps_parameters():
    """Updating a Uniform-distributed property updates the value but not the
    distribution parameters."""
    prop = MaterialProperty(
        name="x",
        value=1.0,
        lower_bound=0.0,
        upper_bound=2.0,
        distribution=DistributionParameters(name="Uniform"),
    )
    material = Material(
        name="m",
        material_relations=[MaterialRelation(name="r", properties=[prop])],
    )
    material.update_from_dict({"x": 1.5})
    assert prop.value == 1.5  # ruff: ignore[float-equality-comparison]
    assert prop.distribution.name == "Uniform"


@pytest.mark.parametrize(
    "names", [("lower", "upper"), ("minimum", "maximum")], ids=["current", "legacy"]
)
@pytest.mark.parametrize("bounds", [{}, {"lower_bound": 80.0, "upper_bound": 130.0}])
def test_to_parameter_space_uniform(names, bounds):
    """Check that a uniform property whose bounds are wider than its distribution, as
    the default ones, can be exported as a parameter space."""
    prop = MaterialProperty(
        name="x",
        value=100.0,
        distribution={"name": "Uniform", names[0]: 90.0, names[1]: 110.0},
        **bounds,
    )
    material = Material(
        name="m",
        material_relations=[MaterialRelation(name="r", properties=[prop])],
    )
    distribution = material.to_parameter_space().distributions["x"]
    assert distribution.math_lower_bound == pytest.approx([90.0])
    assert distribution.math_upper_bound == pytest.approx([110.0])


@pytest.mark.parametrize("distribution_name", ["LogNormal", "Beta"])
def test_unsupported_distribution_raises(distribution_name):
    """Building a property with an unsupported distribution raises."""
    with pytest.raises(
        ValueError, match="Only deterministic, Normal, Uniform, Triangular"
    ):
        MaterialProperty(
            name="x",
            value=1.0,
            distribution=DistributionParameters(name=distribution_name),
        )


def test_to_parameter_space_includes_deterministic_variable():
    """A deterministic property explicitly requested is added as a design variable."""
    mat_rel = MaterialRelation(
        name="r",
        properties=[
            MaterialProperty(
                name="young_modulus",
                value=2.1e5,
                lower_bound=1.9e5,
                upper_bound=2.3e5,
                distribution=DistributionParameters(name="Normal", mu=2.1e5, sigma=1e2),
            ),
            MaterialProperty(name="nu_p", value=0.3, lower_bound=0.2, upper_bound=0.4),
        ],
    )
    material = Material(name="m", material_relations=[mat_rel])
    parameter_space = material.to_parameter_space(
        variable_names=["young_modulus", "nu_p"]
    )
    assert set(parameter_space.variable_names) == {"young_modulus", "nu_p"}


def test_create_material_from_legacy_grammar():
    """A material can be created from a legacy JSON grammar and default values."""
    material = create_material_from_legacy_grammar(
        "Ta6v",
        MATERIAL_TEST_REFERENCES / "Ta6v_legacy_grammar.json",
        default_values={"young_modulus": 2.1e5, "nu_p": 0.3},
    )
    assert material.name == "Ta6v"
    values = material.get_values_as_dict()
    assert values["young_modulus"] == 2.1e5  # ruff: ignore[float-equality-comparison]
    assert values["nu_p"] == 0.3  # ruff: ignore[float-equality-comparison]


def test_material_relation_keeps_metadata_on_reload(tmp_wd):
    """Check that reloading a material relation keeps its original generic metadata."""
    mat_rel = MaterialRelation(name="Ta6v")
    mat_rel.metadata.generic["datetime"] = "01-01-2000_00-00-00"
    mat_rel.to_json(file_name="mat_rel.json")
    mat_rel_loaded = MaterialRelation.from_json("mat_rel.json")
    assert mat_rel_loaded.metadata.generic == mat_rel.metadata.generic


@pytest.mark.parametrize("same_relation", [True, False])
def test_material_duplicated_property_names(tmp_wd, same_relation):
    """A property name used twice raises, in one relation or over two, also from a
    JSON file."""
    young = MaterialProperty(name="young_modulus", value=2.1e5)
    duplicate = MaterialProperty(name="young_modulus", value=355.0)
    nu = MaterialProperty(name="nu_p", value=0.3)
    if same_relation:
        relations = [
            MaterialRelation(name="elastic", properties=[young, nu, duplicate])
        ]
    else:
        relations = [
            MaterialRelation(name="elastic", properties=[young, nu]),
            MaterialRelation(name="plastic", properties=[duplicate]),
        ]
    match = (
        r"The property names of the material Ta6v shall be unique over all its "
        r"material relations; duplicated: \['young_modulus'\]\."
    )
    with pytest.raises(ValueError, match=match):
        Material(name="Ta6v", material_relations=relations)

    Material.model_construct(name="Ta6v", material_relations=relations).to_json(
        file_name="material.json"
    )
    with pytest.raises(ValueError, match=match):
        Material.from_json("material.json")


def test_material_property_value_out_of_bounds():
    """A material property value shall be within the bounds of the property."""
    with pytest.raises(
        ValueError,
        match=r"The value 3\.0 of the material property E is out of its bounds "
        r"\[0\.0, 2\.0\]\.",
    ):
        MaterialProperty(name="E", value=3.0, lower_bound=0.0, upper_bound=2.0)


@pytest.fixture
def normal_material():
    """A material with two properties having a normal distribution."""
    return Material(
        name="m",
        material_relations=[
            MaterialRelation(
                name="r",
                properties=[
                    MaterialProperty(
                        name=name,
                        value=100.0,
                        lower_bound=-150.0,
                        upper_bound=150.0,
                        distribution=DistributionParameters(
                            name="Normal", mu=100.0, sigma=5.0
                        ),
                    )
                    for name in ("x", "y")
                ],
            )
        ],
    )


@pytest.mark.parametrize(
    ("value", "match"),
    [
        (200.0, "out of its bounds"),
        (-100.0, "cannot be scaled"),
        (0.0, "cannot be scaled"),
    ],
)
def test_update_from_dict_invalid(normal_material, value, match):
    """Check that an invalid value is rejected without updating any property."""
    expected = normal_material.model_copy(deep=True)
    with pytest.raises(ValueError, match=match):
        normal_material.update_from_dict({"x": 110.0, "y": value})
    assert normal_material == expected


@pytest.mark.parametrize(
    ("settings", "error", "match"),
    [
        (
            InterfacedDistributionSettings(name="Normal", parameters=(100.0, 5.0)),
            TypeError,
            "is defined by InterfacedDistributionSettings, which is not supported",
        ),
    ],
)
def test_update_from_parameter_space_invalid(normal_material, settings, error, match):
    """Check that a distribution which is not supported is rejected without updating
    any property."""
    expected = normal_material.model_copy(deep=True)
    parameter_space = ParameterSpace()
    add_random_variable_interface(
        parameter_space, "x", DistributionParameters(name="Normal", mu=1.0, sigma=0.1)
    )
    add_random_variable_interface(parameter_space, "y", settings)
    with pytest.raises(error, match=match):
        normal_material.update_from_parameter_space(parameter_space)
    assert normal_material == expected


SCALED_DISTRIBUTIONS = [
    {"name": "Normal", "mu": 100.0, "sigma": 5.0},
    {"name": "Triangular", "lower": 90.0, "mode": 95.0, "upper": 115.0},
    {"name": "Weibull", "location": 0.0, "scale": 105.0, "shape": 20.0},
    {"name": "Weibull", "location": 60.0, "scale": 45.0, "shape": 3.0},
    {
        "name": "Weibull",
        "location": 120.0,
        "scale": 20.0,
        "shape": 3.0,
        "use_weibull_min": False,
    },
    {"name": "Exponential", "loc": 90.0, "rate": 0.1},
]

DISTRIBUTION_MEANS = [
    100.0,
    100.0,
    105.0 * gamma(1.05),
    60.0 + 45.0 * gamma(4 / 3),
    120.0 - 20.0 * gamma(4 / 3),
    100.0,
]


def _create_material(distribution, value=100.0, **bounds):
    """Create a material with a single property ``x``."""
    prop = MaterialProperty(name="x", value=value, distribution=distribution, **bounds)
    return Material(
        name="m", material_relations=[MaterialRelation(name="r", properties=[prop])]
    )


@pytest.mark.parametrize("distribution", SCALED_DISTRIBUTIONS)
def test_update_from_dict_scales_distribution(tmp_wd, distribution):
    """Check that a distribution is scaled to a new value: the value is its mean, and
    its coefficient of variation and its skewness are kept.

    The updated material can be saved and loaded.
    """
    material = _create_material(distribution)
    initial = material.to_parameter_space().distributions["x"].marginals[0].distribution
    material.update_from_dict({"x": 120.0})
    assert material.get_property("r", "x").value == pytest.approx(120.0)
    updated = material.to_parameter_space().distributions["x"].marginals[0].distribution
    assert updated.getMean()[0] == pytest.approx(120.0)
    assert updated.getStandardDeviation()[0] / 120.0 == pytest.approx(
        initial.getStandardDeviation()[0] / initial.getMean()[0]
    )
    assert updated.getSkewness()[0] == pytest.approx(
        initial.getSkewness()[0], rel=1e-4, abs=1e-6
    )

    material.to_json()
    assert Material.from_json("m.json") == material


@pytest.mark.parametrize(
    ("distribution", "mean"), zip(SCALED_DISTRIBUTIONS, DISTRIBUTION_MEANS, strict=True)
)
def test_update_from_dict_back_to_mean(distribution, mean):
    """Check that a distribution is recovered when its mean is set again."""
    material = _create_material(distribution)
    prop = material.get_property("r", "x")
    expected = prop.distribution.model_dump()
    material.update_from_dict({"x": 120.0})
    material.update_from_dict({"x": mean})
    assert prop.distribution.model_dump() == pytest.approx(expected)


@pytest.mark.parametrize("distribution", SCALED_DISTRIBUTIONS)
def test_update_from_dict_opposite_sign(distribution):
    """Check that a distribution cannot be scaled to a value of opposite sign."""
    with pytest.raises(ValueError, match="cannot be scaled from the mean"):
        _create_material(distribution).update_from_dict({"x": -100.0})


def test_update_from_dict_negative_weibull():
    """Check the scaling of a Weibull distribution of a negative property."""
    material = _create_material(
        {
            "name": "Weibull",
            "location": 0.0,
            "scale": 1500.0,
            "shape": 20.0,
            "use_weibull_min": False,
        },
        value=-1460.0,
    )
    material.update_from_dict({"x": -1600.0})
    distribution = material.to_parameter_space().distributions["x"].marginals[0]
    assert distribution.mean == pytest.approx(-1600.0)
    assert distribution.math_upper_bound == pytest.approx(0.0)


@pytest.mark.parametrize("distribution", SCALED_DISTRIBUTIONS)
def test_update_from_parameter_space_distributions(distribution):
    """Check that the supported distributions are set from a parameter space, and
    truncated to the bounds of the property."""
    material = _create_material({}, lower_bound=95.0, upper_bound=110.0)
    parameter_space = ParameterSpace()
    add_random_variable_interface(
        parameter_space, "x", DistributionParameters(**distribution)
    )
    material.update_from_parameter_space(parameter_space)
    assert material.get_property("r", "x").distribution == DistributionParameters(
        **distribution, lower_bound=95.0, upper_bound=110.0
    )
    samples = material.to_parameter_space().compute_samples(100)
    assert samples.min() >= 95.0
    assert samples.max() <= 110.0
