# This file is part of The Batocera Linux Distribution (https://batocera.org).
# Copyright (c) 2026 The Batocera Team.
#
# The Batocera Linux Distribution is free software: you can redistribute it
# and/or modify it under the terms of the GNU Lesser General Public License
# as published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# The Batocera Linux Distribution is distributed in the hope that it will be
# useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Lesser
# General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with The Batocera Linux Distribution. If not, see
# <https://www.gnu.org/licenses/>.
#
# YOU MUST RETAIN THE LICENSE AND COPYRIGHT NOTICES ABOVE IN ANY
# REDISTRIBUTED VERSION OF THIS FILE.

from __future__ import annotations

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from .controller import Controller

_N64_CONTROLLER_GUIDS: Final = {
    '050000007e0500001920000001800000',  # Nintendo Switch N64 controller
    '030000007e0500001920000011810000',
    '05000000c82d00006928000000010000',  # 8BitDo N64 Mod Kit
    '05000000c82d00001930000001000000',  # 8BitDo 64 Bluetooth
    '03000000c82d00001930000011010000',  # 8BitDo 64 wired
}
_N64_CONTROLLER_NAMES: Final = {
    'N64 Controller',
    'Nintendo Co., Ltd. N64 Controller',
    '8BitDo N64 Modkit',
    '8BitDo 64 BT',
    '8BitDo 8BitDo 64 Bluetooth Controller',
}


def is_n64_controller(controller: Controller, /) -> bool:
    """Returns True if the given controller is a Nintendo 64 controller."""
    return controller.guid in _N64_CONTROLLER_GUIDS and controller.name in _N64_CONTROLLER_NAMES
