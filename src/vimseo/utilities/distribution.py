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

from collections.abc import Mapping
from json import dumps
from typing import Any

from gemseo.utils.string_tools import MultiLineString
from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import model_validator

from vimseo.utilities.json_grammar_utils import EnhancedJSONEncoder

DEFAULT_MIN_MAX = 1e12

_LEGACY_NAMES = {"minimum": "lower", "maximum": "upper"}
"""The names of the distribution parameters in the private gemseo fork,
bound to their current names."""

_WEIBULL_NAMES = {"WeibullMin": True, "WeibullMax": False}
"""The names of the OpenTURNS Weibull distributions,
bound to the corresponding value of ``use_weibull_min``."""


class DistributionSettings(BaseModel):
    """Generic settings shared across the distribution kinds handled by vimseo.

    Stock gemseo (>=6.2) only ships one pydantic settings model per distribution
    class (e.g. ``OTNormalDistribution_Settings``); this generic model lets
    vimseo's UI/JSON space definitions stay distribution-agnostic, as it used to
    be with the private gemseo fork this class was ported from.

    The settings written by this fork, e.g. in the JSON files of parameter spaces
    and materials, are still accepted: their ``minimum`` and ``maximum`` are the
    ``lower`` and ``upper`` parameters, and their empty ``parameters`` and their
    ``size`` equal to 1 are dropped.

    A ``Weibull`` distribution is defined on ``[location, +inf[``, or on
    ``]-inf, location]`` if ``use_weibull_min`` is ``False``. The OpenTURNS names
    ``WeibullMin`` and ``WeibullMax`` are also accepted, and converted to ``Weibull``
    with the corresponding ``use_weibull_min``.
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    mode: float | list[float] = 0.0
    lower: float | list[float] = -DEFAULT_MIN_MAX
    upper: float | list[float] = DEFAULT_MIN_MAX
    sigma: float | list[float] = 0.0
    mu: float | list[float] = 1.0
    mean: float | list[float] = 0.0
    loc: float | list[float] = 0.0
    location: float | list[float] = 0.0
    shape: float | list[float] = 1.0
    scale: float | list[float] = 1.0
    use_weibull_min: bool | list[bool] = True
    rate: float | list[float] = 1.0
    lower_bound: float | list[float] | None = None
    upper_bound: float | list[float] | None = None

    @model_validator(mode="before")
    @classmethod
    def _convert_legacy_settings(cls, data: Any) -> Any:
        """Convert the settings written by the private gemseo fork.

        Raises:
            ValueError: When a legacy name and its current name are both given
                with different values.
        """
        if not isinstance(data, Mapping):
            return data

        data = dict(data)
        for legacy_name, name in _LEGACY_NAMES.items():
            if legacy_name not in data:
                continue

            value = data.pop(legacy_name)
            if name in data and data[name] != value:
                msg = (
                    f"The distribution parameter {name!r} is {data[name]!r} "
                    f"whereas its legacy name {legacy_name!r} is {value!r}."
                )
                raise ValueError(msg)

            data[name] = value

        # The fork wrote an empty ``parameters``,
        # only used by the distributions interfaced from a third-party library,
        # and the size of a scalar variable.
        if "parameters" in data and not len(data["parameters"]):
            del data["parameters"]

        if data.get("size") == 1:
            del data["size"]

        return data

    @model_validator(mode="before")
    @classmethod
    def _convert_weibull_name(cls, data: Any) -> Any:
        """Convert the OpenTURNS names of the Weibull distributions.

        Raises:
            ValueError: When ``use_weibull_min`` is not consistent with the name.
        """
        if not isinstance(data, Mapping) or data.get("name") not in _WEIBULL_NAMES:
            return data

        name = data["name"]
        use_weibull_min = _WEIBULL_NAMES[name]
        if data.get("use_weibull_min", use_weibull_min) != use_weibull_min:
            msg = (
                f"The distribution {name} is not consistent with "
                f"use_weibull_min={data['use_weibull_min']}."
            )
            raise ValueError(msg)

        return {**data, "name": "Weibull", "use_weibull_min": use_weibull_min}


class InterfacedDistributionSettings(BaseModel):
    """Settings to define a distribution interfaced from a third-party library."""

    model_config = ConfigDict(extra="forbid")

    name: str
    parameters: tuple = ()
    lower_bound: float | None = None
    upper_bound: float | None = None


class DistributionParameters(DistributionSettings):
    """Parameters representing a distribution."""

    name: str = ""

    def __str__(self):
        text = MultiLineString()
        text.indent()
        text.add(self.name)
        text.indent()
        text.indent()
        text.add("Parameters:")
        text.add(
            dumps(self.model_dump(), sort_keys=True, indent=10, cls=EnhancedJSONEncoder)
        )
        text.dedent()
        text.dedent()
        text.dedent()
        return str(text)
