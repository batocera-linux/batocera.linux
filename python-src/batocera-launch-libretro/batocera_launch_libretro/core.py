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
from typing import TYPE_CHECKING, ClassVar, Final, Literal, NotRequired, ReadOnly
from typing_extensions import TypedDict

from batocera_common.dataclasses import cached_dataclass, cached_property
from batocera_launch import MissingCore

from .libretro_info import LibretroInfo

if TYPE_CHECKING:
    from collections.abc import Mapping

    from batocera_launch import (
        Controller,
        Controllers,
        DeviceInfoMapping,
        Gun,
        Guns,
        LibretroConfig,
        Rom,
        SystemConfig,
        TrackballSpinners,
    )

    from .emulator import Libretro  # pyrefly: ignore[import-cycle]

_RETROARCH_CORES_DIR: Final = Path('/usr/lib/libretro')
_PEDAL_KEYS: Final = {1: 'c', 2: 'v', 3: 'b', 4: 'n'}

type CoreGunMappingDictKeys = Literal[
    'device',
    'device_p1',
    'device_p2',
    'device_p3',
    'device_p4',
    'p1',
    'p2',
    'p3',
    'p4',
]


class CoreGunMappingRule(TypedDict, closed=True):
    key: str
    value: str
    mapkey: NotRequired[CoreGunMappingDictKeys]
    mapvalue: NotRequired[int]
    mapcorekey: NotRequired[str]
    mapcorevalue: NotRequired[str]


class CoreGunMappingDict(TypedDict, closed=True):
    device: NotRequired[int]
    device_p1: NotRequired[int]
    device_p2: NotRequired[int]
    device_p3: NotRequired[int]
    device_p4: NotRequired[int]
    p1: NotRequired[int]
    p2: NotRequired[int]
    p3: NotRequired[int]
    p4: NotRequired[int]
    gameDependant: NotRequired[list[CoreGunMappingRule]]


class CoreGunMappingItem(TypedDict, closed=True):
    device: ReadOnly[NotRequired[int]]
    device_p1: ReadOnly[NotRequired[int]]
    device_p2: ReadOnly[NotRequired[int]]
    device_p3: ReadOnly[NotRequired[int]]
    device_p4: ReadOnly[NotRequired[int]]
    p1: ReadOnly[NotRequired[int]]
    p2: ReadOnly[NotRequired[int]]
    p3: ReadOnly[NotRequired[int]]
    p4: ReadOnly[NotRequired[int]]
    gameDependant: ReadOnly[NotRequired[list[CoreGunMappingRule]]]


@cached_dataclass
class Core:
    force_slang_shaders: ClassVar[bool] = False
    supports_retroachievements: ClassVar[bool] = False
    gun_mapping: ClassVar[Mapping[str, CoreGunMappingItem] | None] = None
    # labwc rules of the core's info file (labwc: window_rules) to apply at launch
    has_window_rules: ClassVar[bool] = False

    emulator: Libretro

    @property
    def command_env(self) -> Mapping[str, str]:
        return {}

    @cached_property
    def library_prefix(self) -> str:
        return self.emulator.core

    @cached_property
    def library(self) -> Path:
        return _RETROARCH_CORES_DIR / f'{self.library_prefix}_libretro.so'

    @property
    def exists(self) -> bool:
        return self.library.exists() and LibretroInfo.file(self.library_prefix).exists()

    @cached_property
    def info(self) -> LibretroInfo:
        info = LibretroInfo.load(self.library_prefix)

        if info is None:
            raise MissingCore

        return info

    @property
    def system(self) -> str:
        return self.emulator.system

    @property
    def config(self) -> SystemConfig:
        return self.emulator.config

    @property
    def rom(self) -> Rom:
        return self.emulator.rom

    @property
    def metadata(self) -> dict[str, str]:
        return self.emulator.metadata

    @property
    def controllers(self) -> Controllers:
        return self.emulator.controllers

    @property
    def guns(self) -> Guns:
        return self.emulator.guns

    @property
    def trackballs(self) -> TrackballSpinners:
        return self.emulator.trackballs

    @property
    def spinners(self) -> TrackballSpinners:
        return self.emulator.spinners

    @property
    def wheels(self) -> DeviceInfoMapping:
        return self.emulator.wheels

    @cached_property
    def __savestate_features(self) -> Literal['disabled', 'basic', 'serialized', 'deterministic']:
        # The following is based on core_info.c in RetroArch

        savestate = self.info.get_bool('savestate')

        if savestate is False:
            return 'disabled'

        if savestate and (features := self.info.get('savestate_features')) in ('basic', 'serialized'):
            return features

        return 'deterministic'

    @property
    def can_save_state(self) -> bool:
        return self.__savestate_features != 'disabled'

    @cached_property
    def can_rewind(self) -> bool:
        return self.__savestate_features in {'serialized', 'deterministic'} and self.config.get_bool('rewind')

    @property
    def rewind_granularity(self) -> int:
        return 1

    @property
    def rewind_buffer_size(self) -> int:
        return 20

    @cached_property
    def runahead(self) -> int:
        if self.__savestate_features == 'deterministic':
            return self.config.get_int('runahead', 0)

        return 0

    @property
    def disables_bezel(self) -> bool:
        return False

    @cached_property
    def map_lightguns(self) -> bool:
        return self.config.get_bool('lightgun_map', True)

    @cached_property
    def player1_device_type(self) -> str | None:
        return None

    @cached_property
    def player2_device_type(self) -> str | None:
        return None

    @cached_property
    def player3_device_type(self) -> str | None:
        return None

    @cached_property
    def player4_device_type(self) -> str | None:
        return None

    @cached_property
    def rom_argument(self) -> str | Path | None:
        return self.rom

    def precalibrate_guns(self) -> None:
        return

    def force_gfx_backend(self, default_gfx_backend: str, /) -> str | None:
        return None

    def override_default_gfx_backend(self, default_gfx_backend: str, /) -> str | None:
        return None

    def get_command_arguments(self) -> list[str | Path] | None:
        return None

    def get_analog_mode(self, controller: Controller, /) -> Literal['0', '1']:
        for direction in ('up', 'down', 'left', 'right'):
            if direction in controller.inputs and (
                controller.inputs[direction].type == 'button' or controller.inputs[direction].type == 'hat'
            ):
                return '1'

        return '0'

    def set_button_mappings(self, controller: Controller, button_mappings: dict[str, str], /) -> None:
        return None

    def get_mouse_index(self, controller: Controller, /) -> str:
        return '0'

    def set_core_options(self, core_options: LibretroConfig, /) -> None:
        return None

    def set_gun_core_options(self, core_options: LibretroConfig, /) -> None:
        return None

    def generate_special_configs(self) -> None:
        return None

    def set_config(self, custom_config: LibretroConfig, /) -> None:
        return None

    def get_pedal_config_name_for_player(self, player_number: int, /) -> str:
        return f'input_player{player_number}_gun_offscreen_shot'

    def set_gun_config_for_player(self, custom_config: LibretroConfig, player_number: int, gun: Gun, /) -> None:
        return None
