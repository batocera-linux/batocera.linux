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

import os
import stat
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
        # the games run fullscreen on their own window; no decoration overlay
        return True

    @cached_property
    def hotkeygen_context(self) -> HotkeysContext:
        return {
            'name': 'gaelco',
            'keys': {'exit': ['KEY_LEFTALT', 'KEY_F4']},
        }

    @cached_property
    def in_game_ratio(self) -> float:
        return 4 / 3

    def needs_overlayfs(self, rom: Path, /) -> bool:
        return True

    @cached_property
    def _game_executable(self) -> Path:
        # the .gaelco launch file holds the path to the game executable, relative to itself
        launch_file = self.rom
        if self.rom.is_dir():
            launch_file = next(self.rom.rglob('*.gaelco'), None)
            if launch_file is None:
                raise BatoceraException(f'No .gaelco file found in {self.rom.source}')

        target = next(
            (s for line in launch_file.read_text().splitlines() if (s := line.strip()) and not s.startswith('#')),
            None,
        )
        if not target:
            raise BatoceraException(f'{launch_file.name} does not name a game executable')

        game = (launch_file.parent / target).resolve()
        if not game.is_file():
            raise BatoceraException(f'game executable {game} not found')
        return game

    @property
    def execution_path(self) -> Path | None:
        return self._game_executable.parent

    def _write_config(self) -> Path:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        ini = self.config_dir / 'gaelco.ini'

        fullscreen = self.config.get_bool('gaelco_fullscreen', True)

        ini.write_text(
            '[display]\n'
            f'fullscreen = {1 if fullscreen else 0}\n'
            f'keep_aspect = {1 if self.config.get_bool("gaelco_keep_aspect", True) else 0}\n'
            f'integer_scale = {1 if self.config.get_bool("gaelco_integer_scale") else 0}\n'
        )
        return ini

    async def configure(self) -> Command:
        game = self._game_executable

        if not os.access(game, os.X_OK):
            game.chmod(game.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

        ini = self._write_config()

        # the gaelco launcher sets LD_PRELOAD to its own gaelco-preload.so and execs the game;
        # the 32-bit loader and game resolve their libraries from /lib32 and the game directory
        environment: dict[str, str | Path] = {
            'GAELCO_INI': ini,
            'LD_LIBRARY_PATH': f'/lib32:/lib:/usr/lib:{_LOADER_DIR}:{game.parent}',
            'LIBGL_DRIVERS_PATH': '/lib32/dri:/usr/lib/dri',
            'SPA_PLUGIN_DIR': '/lib32/spa-0.2:/usr/lib/spa-0.2',
            'PIPEWIRE_MODULE_DIR': '/lib32/pipewire-0.3:/usr/lib/pipewire-0.3',
            'SDL_JOYSTICK_HIDAPI': '0',
        }

        return Command([_LOADER_DIR / 'gaelco', game], env=environment)
