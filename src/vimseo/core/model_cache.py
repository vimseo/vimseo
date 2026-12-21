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

"""The HDF5 cache of the models.

The HDF5 cache of GEMSEO is made for numerical arrays:

- the key of an entry depends on the length of the NumPy type of a string array, so that
  ``"2023"`` taken from an array holding also ``"2024.1"`` does not match ``"2023"``,
- a string which is not ASCII (GEMSEO issue #2057), or a dictionary, cannot be stored.

:class:`.ModelCache` converts these values when they enter and leave the cache, so its
users only handle the original values.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import TYPE_CHECKING
from typing import Any

from gemseo.caches.cache_entry import CacheEntry
from gemseo.caches.hdf5_cache import HDF5Cache
from numpy import array
from numpy import ndarray

if TYPE_CHECKING:
    from collections.abc import Iterator

    from gemseo.typing import JacobianData
    from gemseo.typing import StrKeyMapping

_JSON_PREFIX = "__vimseo_json__:"
"""The prefix of the strings holding a value encoded in JSON, which is always ASCII."""

_JSON_ITEM_PREFIX = "__vimseo_json_item__:"
"""The prefix of the strings holding a dictionary which is an item of an array."""


def _encode_string(value: str) -> str:
    """Return a string that an HDF5 file can store."""
    if value.isascii() and not value.startswith((
        _JSON_PREFIX,
        _JSON_ITEM_PREFIX,
    )):
        return value
    return f"{_JSON_PREFIX}{json.dumps(value)}"


def _to_builtin(value: Any) -> Any:
    """Convert a NumPy value to a builtin one, for the JSON encoder."""
    if hasattr(value, "tolist"):
        return value.tolist()
    msg = f"{type(value).__name__} is not JSON serializable"
    raise TypeError(msg)


def _encode_mapping(name: str, value: Mapping[str, Any]) -> str:
    """Convert a dictionary to its unique text in JSON.

    Raises:
        TypeError: If it holds a value which cannot be stored.
    """
    try:
        return json.dumps(value, sort_keys=True, default=_to_builtin)
    except TypeError as error:
        msg = f"The variable '{name}' cannot be stored in the model cache: {error}."
        raise TypeError(msg) from error


def _encode(name: str, value: Any) -> Any:
    """Convert a value to its unique stored form.

    Args:
        name: The name of the variable.
        value: The value.

    Returns:
        The value to store. Equal strings give equal values of the same type.

    Raises:
        TypeError: If the value cannot be stored.
    """
    if isinstance(value, Mapping):
        return array([f"{_JSON_PREFIX}{_encode_mapping(name, value)}"])

    if isinstance(value, str):
        return _encode_string(value)

    if isinstance(value, ndarray) and value.dtype.kind in "OU" and value.size:
        items = value.ravel().tolist()
        if all(isinstance(item, str) for item in items):
            # A new array has the shortest type holding the strings.
            return array([_encode_string(item) for item in items]).reshape(value.shape)
        if all(isinstance(item, Mapping) for item in items):
            return array([
                f"{_JSON_ITEM_PREFIX}{_encode_mapping(name, item)}" for item in items
            ]).reshape(value.shape)
        msg = (
            f"The variable '{name}' cannot be stored in the model cache: "
            f"its array holds objects which are neither all strings nor all "
            f"dictionaries."
        )
        raise TypeError(msg)

    return value


def _decode(value: Any) -> Any:
    """Convert a stored value to the original one."""
    if isinstance(value, str):
        if value.startswith(_JSON_PREFIX):
            return json.loads(value.removeprefix(_JSON_PREFIX))
        return value

    if isinstance(value, ndarray) and value.dtype.kind == "U":
        items = value.ravel().tolist()
        if items and all(item.startswith(_JSON_ITEM_PREFIX) for item in items):
            items = [json.loads(item.removeprefix(_JSON_ITEM_PREFIX)) for item in items]
            return array(items, dtype=object).reshape(value.shape)
        if any(item.startswith(_JSON_PREFIX) for item in items):
            items = [_decode(item) for item in items]
            if isinstance(items[0], dict):
                return items[0]
            return array(items).reshape(value.shape)

    return value


def _encode_data(data: StrKeyMapping) -> dict[str, Any]:
    """Convert the values of some data to their stored form."""
    return {name: _encode(name, value) for name, value in data.items()}


def _decode_data(data: StrKeyMapping) -> dict[str, Any]:
    """Convert the stored values of some data to the original ones."""
    return {name: _decode(value) for name, value in data.items()}


class ModelCache(HDF5Cache):
    """An HDF5 cache accepting any string and dictionary as value of a variable.

    An existing file of :class:`~gemseo.caches.hdf5_cache.HDF5Cache` can be used.
    """

    def __getitem__(self, input_data: StrKeyMapping) -> CacheEntry:
        entry = super().__getitem__(_encode_data(input_data))
        return CacheEntry(input_data, _decode_data(entry.outputs), entry.jacobian)

    def cache_outputs(
        self, input_data: StrKeyMapping, output_data: StrKeyMapping
    ) -> None:
        super().cache_outputs(_encode_data(input_data), _encode_data(output_data))

    def cache_jacobian(
        self, input_data: StrKeyMapping, jacobian_data: JacobianData
    ) -> None:
        super().cache_jacobian(_encode_data(input_data), jacobian_data)

    @property
    def last_entry(self) -> CacheEntry:
        entry = super().last_entry
        return CacheEntry(
            _decode_data(entry.inputs), _decode_data(entry.outputs), entry.jacobian
        )

    def get_all_entries(self) -> Iterator[CacheEntry]:
        for entry in super().get_all_entries():
            yield CacheEntry(
                _decode_data(entry.inputs), _decode_data(entry.outputs), entry.jacobian
            )
