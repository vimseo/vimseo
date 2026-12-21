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

"""The arguments of the constructor of a model which are inputs of the model.

A model names them in its class attribute ``CONSTRUCTOR_INPUT_NAMES``. Their values are
recorded when the model is created, and are context inputs, see :mod:`.context_inputs`.
"""

from __future__ import annotations

import inspect
from functools import wraps
from typing import TYPE_CHECKING
from typing import Any

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Mapping

_RECORD_NAME = "_constructor_arguments"
"""The name of the attribute of a model holding its arguments, during its creation."""

_IS_RECORDER = "_is_constructor_recorder"
"""The name of the attribute telling that a constructor records its arguments."""


def _record_arguments(
    record: dict[str, Any],
    signature: inspect.Signature,
    instance: Any,
    args: tuple[Any, ...],
    kwargs: Mapping[str, Any],
) -> None:
    """Record the arguments of a call to a constructor.

    The constructors of the parent classes are called after the one of the class: the
    value given to the first constructor naming the argument is the one recorded.
    """
    try:
        bound = signature.bind(instance, *args, **kwargs)
    except TypeError:
        # The call to the constructor raises this error.
        return
    bound.apply_defaults()
    for name in instance.CONSTRUCTOR_INPUT_NAMES:
        if name in signature.parameters:
            record["named"].setdefault(name, bound.arguments[name])
        elif name in kwargs:
            # Only kept if no constructor names the argument in its signature.
            record["others"].setdefault(name, kwargs[name])


def _create_recorder(constructor: Callable) -> Callable:
    """Return a constructor recording its arguments before it runs."""
    signature = inspect.signature(constructor)

    @wraps(constructor)
    def recorder(self, *args, **kwargs):
        record = self.__dict__.setdefault(_RECORD_NAME, {"named": {}, "others": {}})
        _record_arguments(record, signature, self, args, kwargs)
        constructor(self, *args, **kwargs)

    # Read by the tools which do not follow ``__wrapped__``.
    recorder.__signature__ = signature
    setattr(recorder, _IS_RECORDER, True)
    return recorder


def record_constructor_arguments(cls: type, base_class: type) -> None:
    """Make the constructors of a model class record their arguments.

    The constructors of its parent classes are concerned too, since an argument passed
    through ``**options`` has its default value in one of them.

    Args:
        cls: The class of the model.
        base_class: The base class of the models, whose constructor is unchanged.
    """
    for class_ in cls.__mro__:
        if not issubclass(class_, base_class) or class_ is base_class:
            continue
        constructor = class_.__dict__.get("__init__")
        if constructor is not None and not hasattr(constructor, _IS_RECORDER):
            class_.__init__ = _create_recorder(constructor)


def pop_constructor_arguments(instance: Any) -> dict[str, Any]:
    """Return the recorded arguments of the constructor of a model, and forget them."""
    record = instance.__dict__.pop(_RECORD_NAME, None)
    return {} if record is None else {**record["others"], **record["named"]}
