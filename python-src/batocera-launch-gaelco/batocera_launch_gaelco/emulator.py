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

import platform
from pathlib import Path
from typing import Final

from batocera_common.dataclasses import cached_dataclass, cached_property
from batocera_launch import BatoceraException, Command, Emulator, HotkeysContext

_LOADER_DIR: Final = Path('/usr/bin/gaelco-loader')


@cached_dataclass
class Gaelco(Emulator):
    needs_sdl_game_controller_config = True

    @property
    def handles_bezels(self) -> bool:
        return self.config.get_str('gaelco_aspect', '4:3') != '4:3'

    @cached_property
    def hotkeygen_context(self) -> HotkeysContext:
        return {
            'name': 'gaelco',
            'keys': {'exit': ['KEY_LEFTALT', 'KEY_F4']},
        }

    @cached_property
    def in_game_ratio(self) -> float:
        aspect = self.config.get_str('gaelco_aspect', '4:3')
        if aspect in ('stretch', 'fit'):
            return self.resolution.width / self.resolution.height
        width, _, height = aspect.partition(':')
        return int(width) / int(height) if width.isdigit() and height.isdigit() else 4 / 3

    @property
    def execution_path(self) -> Path | None:
        return self.rom.parent

    def _write_config(self) -> Path:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        ini = self.config_dir / 'gaelco.ini'

        fullscreen = self.config.get_bool('gaelco_fullscreen', True)

        ini.write_text(
            '[display]\n'
            f'fullscreen = {1 if fullscreen else 0}\n'
            f'aspect_ratio = {self.config.get_str("gaelco_aspect", "4:3")}\n'
            f'widescreen_hud = {self.config.get_str("gaelco_widescreen_hud", "edges")}\n'
            f'integer_scale = {1 if self.config.get_bool("gaelco_integer_scale") else 0}\n'
            f'render_scale = {self.config.get_int("gaelco_render_scale", 0)}\n'
            f'filter = {self.config.get_str("gaelco_filter", "bilinear")}\n'
            f'crt_scanline = {self.config.get_int("gaelco_crt_scanline", 40)}\n'
            f'crt_mask = {self.config.get_int("gaelco_crt_mask", 30)}\n'
            f'crt_glow = {self.config.get_int("gaelco_crt_glow", 20)}\n'
            f'crt_curvature = {self.config.get_int("gaelco_crt_curvature", 0)}\n'
            '[controls]\n'
            f'force_feedback = {self.config.get_int("gaelco_force_feedback", 100)}\n'
        )
        return ini

    async def configure(self) -> Command:
        # the game runs straight from its MAME CHD image; what it writes goes to the save directory
        game = self.rom
        if game.suffix.lower() != '.chd':
            raise BatoceraException(f'{game.name} is not a CHD image')

        ini = self._write_config()

        # the gaelco launcher sets LD_PRELOAD to its own gaelco-preload.so and runs the game
        environment: dict[str, str | Path] = {
            'GAELCO_INI': ini,
            'SDL_JOYSTICK_HIDAPI': '0',
            'GAELCO_SAVE_DIR': self.saves_dir / self.config.rom.stem,
        }

        if platform.machine() == 'aarch64':
            # box64 runs the 32-bit loader and game, with the libraries it does not run natively
            environment['BOX64_LD_LIBRARY_PATH'] = f'/lib32:{_LOADER_DIR}'
            return Command(['box64', _LOADER_DIR / 'gaelco', game], env=environment)

        # the 32-bit loader and game resolve their libraries from /lib32
        environment |= {
            'LD_LIBRARY_PATH': f'/lib32:/lib:/usr/lib:{_LOADER_DIR}',
            'LIBGL_DRIVERS_PATH': '/lib32/dri:/usr/lib/dri',
            'SPA_PLUGIN_DIR': '/lib32/spa-0.2:/usr/lib/spa-0.2',
            'PIPEWIRE_MODULE_DIR': '/lib32/pipewire-0.3:/usr/lib/pipewire-0.3',
        }

        return Command([_LOADER_DIR / 'gaelco', game], env=environment)
