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

"""A material property."""

from __future__ import annotations

from math import gamma
from typing import Any

from pydantic import BaseModel
from pydantic import Field
from pydantic import field_validator
from pydantic import model_validator

from vimseo.utilities.distribution import DEFAULT_MIN_MAX
from vimseo.utilities.distribution import DistributionParameters

#: The distribution names a material property can be defined with,
#: ``""`` standing for a deterministic property.
SUPPORTED_DISTRIBUTIONS = (
    "",
    "Normal",
    "Uniform",
    "Triangular",
    "Weibull",
    "Exponential",
)

_SCALED_PARAMETERS = {
    "Normal": ("mu", "sigma"),
    "Triangular": ("lower", "mode", "upper"),
    "Weibull": ("location", "scale"),
    "Exponential": ("loc",),
}
"""The parameters proportional to the variable, for the distributions scaled when the
value of the property is updated."""


def _compute_mean(distribution: DistributionParameters) -> float:
    """Compute the mean of a scaled distribution, without its truncation."""
    if distribution.name == "Normal":
        return distribution.mu
    if distribution.name == "Triangular":
        return (distribution.lower + distribution.mode + distribution.upper) / 3
    if distribution.name == "Exponential":
        return distribution.loc + 1 / distribution.rate
    offset = distribution.scale * gamma(1 + 1 / distribution.shape)
    return distribution.location + (offset if distribution.use_weibull_min else -offset)


class MaterialProperty(BaseModel):
    """A material property."""

    name: str
    description: str = ""
    value: float
    lower_bound: float = -DEFAULT_MIN_MAX
    upper_bound: float = DEFAULT_MIN_MAX
    distribution: DistributionParameters = Field(
        default_factory=lambda: DistributionParameters()
    )

    @field_validator("distribution")
    @classmethod
    def _check_supported_distribution(
        cls, distribution: DistributionParameters
    ) -> DistributionParameters:
        """Reject distributions that a material property cannot handle."""
        if distribution.name not in SUPPORTED_DISTRIBUTIONS:
            msg = (
                f"Only deterministic, {', '.join(SUPPORTED_DISTRIBUTIONS[1:-1])} and "
                f"{SUPPORTED_DISTRIBUTIONS[-1]} distributions are supported "
                f"for a material property, got a {distribution.name} distribution."
            )
            raise ValueError(msg)
        return distribution

    @model_validator(mode="after")
    def _check_value_in_bounds(self) -> MaterialProperty:
        """Reject a value out of the bounds of the property."""
        if not self.lower_bound <= self.value <= self.upper_bound:
            msg = (
                f"The value {self.value} of the material property {self.name} is out "
                f"of its bounds [{self.lower_bound}, {self.upper_bound}]."
            )
            raise ValueError(msg)
        return self

    def model_post_init(self, __context: Any) -> None:
        """Set the distribution bounds equal to the property bounds."""
        if self.distribution:
            self.distribution.lower_bound = self.lower_bound
            self.distribution.upper_bound = self.upper_bound

    def _get_updated(self, value: float) -> MaterialProperty:
        """Return a copy of the property with a new value.

        Args:
            value: The new value.

        Raises:
            ValueError: If the value is out of the bounds of the property, or if the
                distribution cannot be scaled to it.
        """
        data = self.model_dump()
        data["value"] = value
        # A Uniform distribution is left unchanged: the value of the property is not
        # its mean in general, but any value within its bounds.
        name = self.distribution.name
        if name not in _SCALED_PARAMETERS:
            return MaterialProperty(**data)

        mean = _compute_mean(self.distribution)
        if value != mean:
            if value * mean <= 0:
                msg = (
                    f"The {name} distribution of the material property {self.name} "
                    f"cannot be scaled from the mean {mean} to {value}: they must be "
                    f"non-zero and have the same sign."
                )
                raise ValueError(msg)
            factor = value / mean
            parameters = data["distribution"]
            for parameter_name in _SCALED_PARAMETERS[name]:
                parameters[parameter_name] *= factor
            if name == "Normal":
                # Without round-off error.
                parameters["mu"] = value
            elif name == "Exponential":
                parameters["rate"] /= factor
        return MaterialProperty(**data)
