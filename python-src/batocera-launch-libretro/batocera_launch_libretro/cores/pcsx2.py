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

import re
from typing import TYPE_CHECKING

from batocera_common.dataclasses import cached_dataclass
from batocera_launch_libretro import Core, GLCoreForceMixin

if TYPE_CHECKING:
    from batocera_launch import LibretroConfig


@cached_dataclass
class Pcsx2(GLCoreForceMixin, Core):
    def set_core_options(self, core_options: LibretroConfig, /) -> None:
        # Fast Boot
        core_options.set_from_config('pcsx2_fastboot', 'lr_pcsx2_fast_boot', default='disabled')
        # Fast CD/DVD Access
        core_options.set_from_config('pcsx2_fastcdvd', 'lr_pcsx2_fast_cdvd', default='disabled')
        # Enable Cheats
        core_options.set_from_config('pcsx2_enable_cheats', 'lr_pcsx2_cheats', default='disabled')
        # Language Unlock
        core_options.set_from_config('pcsx2_hint_language_unlock', 'lr_pcsx2_language_unlock', default='disabled')
        # System Memory
        core_options.set_from_config('pcsx2_system_memory', 'lr_pcsx2_system_memory', default='32MB')
        # USB Camera
        core_options.set_from_config('pcsx2_usb_camera', 'lr_pcsx2_usb_camera', default='disabled')
        # Multitap
        core_options.set_from_config('pcsx2_multitap', 'lr_pcsx2_multitap', default='disabled')
        # Analog Button Combo
        core_options.set_from_config('pcsx2_analog_combo1', 'lr_pcsx2_analog_combo', default='disabled')
        core_options.set_from_config('pcsx2_analog_combo2', 'lr_pcsx2_analog_combo', default='disabled')
        # Renderer
        renderer = self.config.get('lr_pcsx2_renderer')
        if renderer == 'Software (SW)':
            core_options.set('pcsx2_renderer', 'Software (SW)')
        elif self.config.get('gfxbackend') == 'vulkan':
            core_options.set('pcsx2_renderer', 'paraLLEl-GS' if renderer == 'paraLLEl-GS' else 'Vulkan')
        else:
            core_options.set('pcsx2_renderer', 'OpenGL')
        # Render resolution
        resolution = self.config.get_str('lr_pcsx2_resolution', '1x (Native)')
        # older choices were any multiple up to 16x, the core now takes 1x, 2x, 4x or 8x
        if match := re.match(r'(\d+)x Native', resolution):
            scale = max(n for n in (1, 2, 4, 8) if n <= int(match[1]))
            resolution = '1x (Native)' if scale == 1 else f'{scale}x'
        core_options.set('pcsx2_upscale_multiplier', resolution)
        # Texture Filtering
        core_options.set_from_config('pcsx2_texture_filtering', 'lr_pcsx2_texture_filtering', default='Bilinear (PS2)')
        # Trilinear Filtering
        core_options.set_from_config('pcsx2_trilinear_filtering', 'lr_pcsx2_trilinear_filtering', default='Automatic')
        # Anisotropic Filtering
        core_options.set_from_config('pcsx2_anisotropic_filtering', 'lr_pcsx2_anisotropic', default='disabled')
        # Dithering
        core_options.set_from_config('pcsx2_dithering', 'lr_pcsx2_dithering', default='Unscaled')
        # Blending Accuracy
        core_options.set_from_config('pcsx2_blending_accuracy', 'lr_pcsx2_blending', default='Basic')
        # Widescreen hint
        widescreenhint = self.config.get('ratio')
        if widescreenhint == '16/9' or widescreenhint == 'full':
            core_options.set('pcsx2_widescreen_hint', 'enabled (16:9)')
        elif widescreenhint == '16/10':
            core_options.set('pcsx2_widescreen_hint', 'enabled (16:10)')
        elif widescreenhint == '21/9':
            core_options.set('pcsx2_widescreen_hint', 'enabled (21:9)')
        elif widescreenhint == '32/9':
            core_options.set('pcsx2_widescreen_hint', 'enabled (32:9)')
        else:
            core_options.set('pcsx2_widescreen_hint', 'disabled')
