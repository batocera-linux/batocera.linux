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

from batocera_common.configparser import CaseSensitiveConfigParser
from batocera_common.dataclasses import cached_dataclass, cached_property
from batocera_launch import Command, Controller, Emulator, HotkeysContext

if TYPE_CHECKING:
    from pathlib import Path

# option: (Ikemen key, engine default)
_VIDEO_OPTIONS: Final = {
    'ikemen_vsync': ('VSync', '1'),
    'ikemen_keep_aspect': ('KeepAspect', '1'),
    'ikemen_scaling': ('WindowScaleMode', '1'),
}

_FIGHT_RATIOS: Final = {
    'stage': (-1, -1),
    'screen': (0, 0),
    '4:3': (4, 3),
    '16:9': (16, 9),
}


@cached_dataclass
class Ikemen(Emulator):
    needs_sdl_game_controller_config = True

    @cached_property
    def hotkeygen_context(self) -> HotkeysContext:
        return {
            'name': 'ikemen',
            'keys': {'exit': ['KEY_LEFTALT', 'KEY_F4'], 'menu': 'KEY_ESC'},
        }

    @property
    def execution_path(self) -> Path | None:
        return self.rom

    @property
    def config_path(self) -> Path:
        return self.rom / 'save' / 'config.ini'

    def read_config(self) -> CaseSensitiveConfigParser:
        config = CaseSensitiveConfigParser(interpolation=None, strict=False)
        config.read(self.config_path)
        return config

    @cached_property
    def in_game_ratio(self) -> float:
        config = self.read_config()
        if config.get('Video', 'KeepAspect', fallback='1') == '0':
            return self.resolution.width / self.resolution.height
        # unset sizes fall back to the engine defaults
        return config.getint('Video', 'GameWidth', fallback=1280) / config.getint('Video', 'GameHeight', fallback=720)

    async def configure(self) -> Command:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        config = self.read_config()

        if not config.has_section('Video'):
            config.add_section('Video')
        config.set('Video', 'Fullscreen', '1')
        # the multisampled framebuffer is incomplete with Mesa and leaves a black screen
        config.set('Video', 'MSAA', '0')
        for option, (key, default) in _VIDEO_OPTIONS.items():
            config.set('Video', key, str(self.config.get(option, default)))
        fight_width, fight_height = _FIGHT_RATIOS.get(self.config.get_str('ikemen_fight_ratio', 'stage'), (-1, -1))
        config.set('Video', 'FightAspectWidth', str(fight_width))
        config.set('Video', 'FightAspectHeight', str(fight_height))

        for player in range(1, 5):
            section = f'Joystick_P{player}'
            if not config.has_section(section):
                config.add_section(section)
            pad = Controller.find_player_number(self.controllers, player)
            config.set(section, 'Joystick', str(pad.index if pad is not None else -1))

        with self.config_path.open('w') as fp:
            config.write(fp)

        return Command(['/usr/bin/ikemen'])
