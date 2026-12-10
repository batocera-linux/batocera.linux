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

from typing import TYPE_CHECKING

from batocera_common.dataclasses import cached_dataclass
from batocera_launch_libretro import Core

from ._hatari_core import HatariConfigMixin

if TYPE_CHECKING:
    from batocera_launch import LibretroConfig


@cached_dataclass
class Hatari(HatariConfigMixin, Core):
    def set_core_options(self, core_options: LibretroConfig, /) -> None:
        # Floppy
        core_options.set_from_config('hatari_floppy_sound', default='enabled')
        core_options.set_from_config('hatari_floppy_sound_volume', default='75')
        core_options.set_from_config('hatari_drive_leds', default='enabled')

        # Virtual Keyboard
        core_options.set_from_config('hatari_vkbd', default='enabled')
        core_options.set_from_config('hatari_vkbd_button', default='x')
