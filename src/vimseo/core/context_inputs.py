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
also on what the model is, e.g. its version. These values are inputs of the model too, so
that the cache does not mix the simulations which differ by one of them, and that the
simulations of an archive can be filtered by them.

The context inputs are read-only: their values are set when the model is created.
"""

from __future__ import annotations

from strenum import StrEnum


class ContextInputNames(StrEnum):
    """The names of the context inputs."""

    model_version = "model_version"
    """The version of the model, from its class attribute ``VERSION``."""
