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

"""The context inputs of the models.

The outputs of a model do not only depend on the values passed to its components, but
also on what the model is, e.g. its version or some arguments of its constructor, see
:mod:`.constructor_inputs`. These values are inputs of the model too, so
that the cache does not mix the simulations which differ by one of them, and that the
simulations of an archive can be filtered by them.

The context inputs are read-only: their values are set when the model is created.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING
from typing import Any

from numpy import array
from numpy import array_equal
from numpy import atleast_1d
from numpy import bool_
from numpy import generic
from numpy import ndarray
from strenum import StrEnum

if TYPE_CHECKING:
    from collections.abc import Iterable


class ContextInputNames(StrEnum):
    """The names of the context inputs."""

    model_version = "model_version"
    """The version of the model, from its class attribute ``VERSION``."""

    solver = "solver"
    """The name of the solver, from the class attribute ``SOLVER`` of the model."""

    solver_version = "solver_version"
    """The version of the solver, from the configuration of the solver."""


def _to_builtin(value: Any) -> Any:
    """Convert a value nested in a dictionary to a type of the JSON format."""
    if isinstance(value, (ndarray, generic)):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    msg = f"it holds an object of type {type(value).__name__}"
    raise TypeError(msg)


def _get_kinds(values: Iterable[Any]) -> set[str]:
    """Return the kinds of the items of nested sequences."""
    kinds = set()
    for value in values:
        if isinstance(value, (list, tuple)):
            kinds |= _get_kinds(value)
        elif isinstance(value, (str, Path)):
            kinds.add("string")
        elif isinstance(value, (bool, bool_)):
            kinds.add("boolean")
        else:
            kinds.add("other")
    return kinds


def to_input_value(value: Any) -> ndarray:
    """Convert a value to an input of a model, without changing how it reads.

    A dictionary is the item of an array of length one, as any scalar input: GEMSEO needs
    the size of the inputs.

    Args:
        value: A number, a string, a boolean, a path, a sequence of them or a dictionary.

    Returns:
        An array holding a copy of the value.

    Raises:
        TypeError: If the value cannot be an input.
    """
    if isinstance(value, Mapping):
        return array([json.loads(json.dumps(value, default=_to_builtin))], dtype=object)
    if isinstance(value, (list, tuple)):
        value = [str(item) if isinstance(item, Path) else item for item in value]
        if len(_get_kinds(value)) > 1:
            # NumPy would convert all of them to strings, or the booleans to numbers.
            msg = "its items have different types"
            raise TypeError(msg)
    elif isinstance(value, Path):
        value = str(value)
    elif isinstance(value, ndarray) and value.dtype.kind == "O":
        # A dictionary, or e.g. strings coming from a DataFrame.
        items = value.tolist()
        return to_input_value(
            items[0] if value.shape == (1,) and isinstance(items[0], Mapping) else items
        )
    try:
        array_ = atleast_1d(value).copy()
    except ValueError:
        msg = "its items have different sizes"
        raise TypeError(msg) from None
    if array_.dtype.kind not in "biufcU":
        msg = f"it is of type {type(value).__name__}"
        raise TypeError(msg)
    return array_


def is_same_value(value: Any, other_value: Any) -> bool:
    """Return whether two values of a context input are equal.

    Args:
        value: The value set by the model, see :func:`to_input_value`.
        other_value: The other value.
    """
    try:
        other_value = to_input_value(other_value)
    except TypeError:
        return False
    if "O" in (value.dtype.kind, other_value.dtype.kind):
        # A text comparison, so that NaN is equal to itself in a dictionary.
        return json.dumps(value.tolist(), sort_keys=True) == json.dumps(
            other_value.tolist(), sort_keys=True
        )
    return array_equal(
        value,
        other_value,
        equal_nan=value.dtype.kind in "fc" and other_value.dtype.kind in "fc",
    )
