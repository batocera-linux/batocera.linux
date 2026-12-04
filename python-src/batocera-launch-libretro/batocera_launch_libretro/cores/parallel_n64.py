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

from typing import TYPE_CHECKING, ClassVar

from batocera_common.dataclasses import cached_dataclass
from batocera_launch_libretro import RACore

from ._n64_core import N64ControllerRemapMixin

if TYPE_CHECKING:
    from batocera_launch import LibretroConfig


@cached_dataclass
class ParallelN64(N64ControllerRemapMixin, RACore):
    n64_controller_option: ClassVar = 'parallel-n64'

    @property
    def gfx_plugin(self) -> str:
        return self.config.get_str('parallel-n64-gfxplugin') or (
            'parallel' if self.config.get('gfxbackend') == 'vulkan' else 'gliden64'
        )

    def force_gfx_backend(self, default_gfx_backend: str, /) -> str | None:
        # GLideN64 makes RetroArch switch to glcore, which draws black with a glslp shader
        if default_gfx_backend == 'gl' and self.gfx_plugin == 'gliden64':
            return 'glcore'
        # the core switches RetroArch to vulkan for this plugin
        if self.gfx_plugin == 'parallel':
            return 'vulkan'

        return super().force_gfx_backend(default_gfx_backend)

    def set_core_options(self, core_options: LibretroConfig, /) -> None:
        core_options.set('parallel-n64-64dd-hardware', 'disabled')
        core_options.set('parallel-n64-boot-device', 'Default')

        # Graphics Plugin
        core_options.set('parallel-n64-gfxplugin', self.gfx_plugin)

        # Video Resolution
        core_options.set_from_config('parallel-n64-screensize', default='320x240')
        core_options.set_from_config('parallel-n64-upscaling', default='1x')

        # Widescreen Hack
        # Increases from 4:3 to 16:9 in 3D games (bad for 2D)
        if (
            self.config.get('parallel-n64-aspectratiohint') == 'widescreen'
            and self.config.get('ratio') == '16/9'
            and self.config.get('bezel') == 'none'
        ):
            aspect = 'widescreen'
        else:
            aspect = 'normal'

        core_options.set('parallel-n64-aspectratiohint', aspect)

        # Texture Filtering
        core_options.set_from_config('parallel-n64-filtering', default='automatic')

        # Controller rumble settings
        for pak_number in range(1, 5):
            pak_default = 'memory' if pak_number == 1 else 'none'
            pak_key = f'parallel-n64-pak{pak_number}'
            pak_value = self.config.get(pak_key, pak_default)

            if pak_value == 'auto_rumble':
                pak_value = 'rumble' if self.metadata.get('controller_rumble') == 'true' else pak_default

            core_options.set(pak_key, pak_value)

        # Joystick deadzone
        core_options.set_from_config(
            'parallel-n64-astick-deadzone',
            'parallel-n64-deadzone',
            default='0' if self.config.use_wheels and self.wheels else '15',
        )

        # Joystick sensitivity
        core_options.set_from_config('parallel-n64-astick-sensitivity', 'parallel-n64-sensitivity', default='100')

        # Nintendo 64-DD
        if self.system == 'n64dd':
            # 64DD Hardware
            core_options.set('parallel-n64-64dd-hardware', 'enabled')
            # Boot device
            core_options.set('parallel-n64-boot-device', '64DD IPL')
