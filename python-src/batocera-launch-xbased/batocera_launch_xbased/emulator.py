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

from pathlib import Path
from typing import Final

from batocera_common.dataclasses import cached_dataclass, cached_property
from batocera_common.paths import CONFIGS
from batocera_launch import Command, Emulator, HotkeysContext

_XBASED_BIN: Final = Path('/usr/bin/xbased/xbased')

# kept in step with the hotkeygen keys below
_HOTKEYS: Final = {
    'hk.menu': 'F1',
    'hk.pause': 'F2',
    'hk.save': 'F5',
    'hk.load': 'F8',
    'hk.turbo': 'Tab',
    'hk.shot': 'F12',
}


@cached_dataclass
class Xbased(Emulator):
    needs_sdl_game_controller_config = True

    @cached_property
    def hotkeygen_context(self) -> HotkeysContext:
        return {
            'name': 'xbased',
            'keys': {
                'exit': ['KEY_LEFTALT', 'KEY_F4'],
                'menu': 'KEY_F1',
                'pause': 'KEY_F2',
                'save_state': 'KEY_F5',
                'restore_state': 'KEY_F8',
                'fastforward': 'KEY_TAB',
                'screenshot': 'KEY_F12',
            },
        }

    @cached_property
    def in_game_ratio(self) -> float:
        match self.config.get_str('xbased_aspect', 'auto'):
            case '16:9':
                return 16 / 9
            case 'stretch':
                return self.resolution.width / self.resolution.height
            case _:
                return 4 / 3

    def _write_config(self) -> None:
        # xbased.ini holds one option a line, name=value or a lone switch
        ini = self.config_dir / 'xbased.ini'
        options: dict[str, str | None] = {}
        if ini.is_file():
            for line in ini.read_text().splitlines():
                if (line := line.strip()) and line[0] not in '#;':
                    key, sep, value = line.partition('=')
                    options[key] = value if sep else None

        options |= _HOTKEYS
        options |= {
            'update.check': '0',
            # the game menu's quit closes xbased instead of opening its dashboard
            'ui.quit': 'exit',
            # the guide button stays batocera's hotkey
            'hkpad.menu': 'none',
            'scale': self.config.get_str('xbased_scale', '1'),
            'aspect': self.config.get_str('xbased_aspect', 'auto'),
            'upscale': self.config.get_str('xbased_upscale', 'bilinear'),
            'fxaa': self.config.get_str('xbased_fxaa', '0'),
            'vsync': self.config.get_str('xbased_vsync', '1'),
            'shaders': self.config.get_str('xbased_shaders', 'hybrid'),
            'rumble': self.config.get_str('xbased_rumble', '1'),
        }

        self.config_dir.mkdir(parents=True, exist_ok=True)
        ini.write_text(''.join(f'{key}\n' if value is None else f'{key}={value}\n' for key, value in options.items()))

    async def configure(self) -> Command:
        self._write_config()

        hdd = self.saves_dir / 'xbased'
        hdd.mkdir(parents=True, exist_ok=True)

        # frame=0: one process drawing its own window, not a game embedded in an X11 frame
        return Command(
            [_XBASED_BIN, 'fullscreen=1', 'frame=0', f'hdd={hdd}', self.rom],
            # its data folder is $XDG_DATA_HOME/xbased
            env={'XDG_DATA_HOME': CONFIGS},
        )
