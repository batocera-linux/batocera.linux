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

import json
from typing import TYPE_CHECKING, Final, TypedDict, cast

from batocera_common.dataclasses import cached_dataclass, cached_property
from batocera_common.fs import atomic_write
from batocera_common.paths import CACHE, CONFIGS, SAVES
from batocera_common.vulkan import get_vulkan_info
from batocera_launch import BatoceraException, Command, Emulator, HotkeysContext
from batocera_launch.devices.n64 import is_n64_controller

if TYPE_CHECKING:
    from pathlib import Path

    from batocera_launch import Controller, Input


class _ButtonBinding(TypedDict):
    id: int


class _AxisBinding(TypedDict):
    id: int
    axis: int
    initial_state: int


class _HatBinding(TypedDict):
    id: int
    direction: int


class _InputItem(TypedDict, total=False):
    Key: _ButtonBinding
    ControllerButton: _ButtonBinding
    ControllerAxis: _AxisBinding
    JoystickButton: _ButtonBinding
    JoystickHat: _HatBinding
    JoystickAxis: _AxisBinding


class _InputProfile(TypedDict):
    inputs: list[list[_InputItem | None]]
    dinput: bool
    deadzone: int


class _InputConfig(TypedDict):
    input_profiles: dict[str, _InputProfile]
    input_profile_binding: list[str]
    controller_assignment: list[str | None]
    controller_enabled: list[bool]
    transfer_pak: list[bool]
    gb_rom_path: list[str]
    gb_ram_path: list[str]
    emulate_vru: bool


class _VideoConfig(TypedDict):
    upscale: int
    ssaa: bool
    integer_scaling: bool
    fullscreen: bool
    widescreen: bool
    vsync: bool
    crt: bool


class _EmulationConfig(TypedDict):
    overclock: bool
    disable_expansion_pak: bool
    usb: bool
    rewind: bool


class _UIConfig(TypedDict):
    theme: int
    rom_dir: str
    recent_roms: list[str]


class _Config(TypedDict):
    input: _InputConfig
    video: _VideoConfig
    emulation: _EmulationConfig
    ui: _UIConfig


class _RetroAchievementsConfig(TypedDict):
    username: str
    token: str
    enabled: bool
    hardcore: bool
    challenge: bool
    leaderboard: bool
    rich_presence: bool


# Batocera input names to Gopher64 input IDs and SDL3 input IDs.
_DEFAULT_INPUTS: Final = {
    'right': (7, 14),  # D-pad right
    'left': (4, 13),  # D-pad left
    'down': (22, 12),  # D-pad down
    'up': (26, 11),  # D-pad up
    'start': (40, 6),  # Start
    'select': (29, (4, 1)),  # Z
    'a': (224, 2),  # B
    'b': (225, 0),  # A
    'r2': (15, (2, 1)),  # C-right
    'y': (13, (2, -1)),  # C-left
    'l2': (14, (3, 1)),  # C-down
    'x': (12, (3, -1)),  # C-up
    'pagedown': (6, 10),  # R
    'pageup': (27, 9),  # L
    'joystick1right': (79, (0, 1)),  # Stick right
    'joystick1left': (80, (0, -1)),  # Stick left
    'joystick1down': (81, (1, 1)),  # Stick down
    'joystick1up': (82, (1, -1)),  # Stick up
    'hotkey': (None, None),  # Hotkey Activator
}
_REQUIRED_VULKAN_FEATURES: Final = frozenset({'storageBuffer8BitAccess', 'storageBuffer16BitAccess'})


def _default_config() -> _Config:
    return {
        'input': {
            'input_profiles': {
                'default': {
                    'inputs': [
                        [
                            {'Key': {'id': key_id}},
                            {'ControllerAxis': {'id': button[0], 'axis': button[1], 'initial_state': 0}}
                            if isinstance(button, tuple)
                            else {'ControllerButton': {'id': button}},
                        ]
                        if key_id is not None and button is not None
                        else [None, None]
                        for key_id, button in _DEFAULT_INPUTS.values()
                    ],
                    'dinput': False,
                    'deadzone': 5,
                },
            },
            'input_profile_binding': ['default'] * 4,
            'controller_assignment': [None] * 4,
            'controller_enabled': [True, False, False, False],
            'transfer_pak': [False] * 4,
            'gb_rom_path': [''] * 4,
            'gb_ram_path': [''] * 4,
            'emulate_vru': False,
        },
        'video': {
            'upscale': 1,
            'ssaa': False,
            'integer_scaling': False,
            'fullscreen': False,
            'widescreen': False,
            'vsync': True,
            'crt': False,
        },
        'emulation': {'overclock': False, 'disable_expansion_pak': False, 'usb': False, 'rewind': False},
        'ui': {'theme': 0, 'rom_dir': '', 'recent_roms': []},
    }


def _read_config(path: Path, /) -> _Config:
    try:
        data: object = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return _default_config()

    if isinstance(data, dict) and all(
        section in data and isinstance(data[section], dict) for section in ('video', 'emulation', 'input', 'ui')
    ):
        return cast('_Config', data)

    raise ValueError(f'Invalid Gopher64 config structure at {path}')


def _joystick_binding(input: Input | None, /) -> _InputItem | None:
    if input is None:
        return None

    match input.type:
        case 'button':
            return {'JoystickButton': {'id': int(input.id)}}
        case 'hat':
            return {'JoystickHat': {'id': int(input.id), 'direction': int(input.value)}}
        case 'axis':
            return {'JoystickAxis': {'id': int(input.id), 'axis': int(input.value), 'initial_state': 0}}
        case _:
            return None


def _n64_input_profile(pad: Controller, /) -> _InputProfile:
    inputs = pad.inputs.copy()
    for direction, opposite in (('joystick1right', 'joystick1left'), ('joystick1down', 'joystick1up')):
        if direction not in inputs and (axis := inputs.get(opposite)) is not None and axis.type == 'axis':
            inputs[direction] = axis.replace(name=direction, value=str(-int(axis.value)))

    return {
        'inputs': [
            [
                {'Key': {'id': key_id}} if key_id is not None else None,
                _joystick_binding(inputs.get(name)) if name != 'hotkey' else None,
            ]
            for name, (key_id, _) in _DEFAULT_INPUTS.items()
        ],
        'dinput': True,
        'deadzone': 5,
    }


def _set_controller_profile(input_config: _InputConfig, pad: Controller, /, *, force_n64: bool) -> None:
    port = pad.player_number - 1
    profile_name = f'Batocera N64 Port {pad.player_number}'
    bindings = input_config['input_profile_binding']
    if bindings[port] not in ('default', profile_name):
        return

    if force_n64 or is_n64_controller(pad):
        input_config['input_profiles'][profile_name] = _n64_input_profile(pad)
        bindings[port] = profile_name
    elif bindings[port] == profile_name:
        bindings[port] = 'default'


@cached_dataclass
class Gopher64(Emulator):
    needs_sdl_game_controller_config = True

    @cached_property
    def hotkeygen_context(self) -> HotkeysContext:
        return {
            'name': 'gopher64',
            'keys': {
                'exit': 'KEY_ESC',
                'pause': ['KEY_LEFTALT', 'KEY_P'],
                'save_state': 'KEY_F5',
                'restore_state': 'KEY_F7',
                'rewind': 'KEY_F6',
                'reset': 'KEY_F12',
                'fastforward': ['KEY_LEFTALT', 'KEY_F'],
            },
        }

    @cached_property
    def saves_dir(self) -> Path:
        return SAVES / 'n64' / 'gopher64'

    def _write_retroachievements_config(self) -> None:
        username = ''
        token = ''

        if self.config.get_bool('retroachievements'):
            username = self.config.get_str('retroachievements.username', '')
            token = self.config.get_str('retroachievements.token', '')

        enabled = bool(username and token)
        settings: _RetroAchievementsConfig = {
            'username': username if enabled else '',
            'token': token if enabled else '',
            'enabled': enabled,
            'hardcore': self.config.get_bool('retroachievements.hardcore'),
            'challenge': self.config.get_bool('retroachievements.challenge_indicators'),
            'leaderboard': self.config.get_bool('retroachievements.leaderboards'),
            'rich_presence': False,
        }

        with atomic_write(self.config_dir / 'retroachievements.json') as temp_path:
            temp_path.write_text(json.dumps(settings, indent=2) + '\n', encoding='utf-8')

    async def configure(self) -> Command:
        # Probe with the same NVIDIA offload setting Gopher64 applies at startup.
        vulkan_info = await get_vulkan_info(extra_env={'__NV_PRIME_RENDER_OFFLOAD': '1'})
        if vulkan_info is None or not any(
            gpu.device_type != 'PHYSICAL_DEVICE_TYPE_CPU' and gpu.features >= _REQUIRED_VULKAN_FEATURES
            for gpu in vulkan_info.gpus
        ):
            raise BatoceraException(
                'Gopher64 requires a Vulkan GPU with both 8-bit and 16-bit storage-buffer support. '
                'No compatible GPU was detected.'
            )

        for directory in (self.config_dir, CACHE / 'gopher64', self.saves_dir / 'saves', self.saves_dir / 'states'):
            directory.mkdir(parents=True, exist_ok=True)

        command = Command(
            ['/usr/bin/gopher64', '--fullscreen', self.rom],
            env={
                'XDG_CONFIG_HOME': CONFIGS,
                'XDG_DATA_HOME': self.saves_dir.parent,
                'XDG_CACHE_HOME': CACHE,
            },
        )

        config_path = self.config_dir / 'config.json'
        config = _read_config(config_path)

        upscale = self.config.get_str('gopher64_upscale', '1')
        config['video'].update(
            {
                'upscale': int(upscale) if upscale in {'1', '2', '4', '8'} else 1,
                'ssaa': self.config.get_bool('gopher64_ssaa'),
                'integer_scaling': self.config.get_bool('gopher64_integer_scaling'),
                'widescreen': self.config.get_bool('gopher64_widescreen'),
                'vsync': self.config.get_bool('gopher64_vsync', True),
                'crt': self.config.get_bool('gopher64_crt'),
            }
        )

        config['emulation'].update(
            {
                'overclock': self.config.get_bool('gopher64_overclock'),
                'disable_expansion_pak': self.config.get_bool('gopher64_disable_expansion_pak'),
                'rewind': self.config.get_bool('gopher64_rewind'),
                'usb': self.config.get_bool('gopher64_usb'),
            }
        )

        input_config = config['input']
        input_config['emulate_vru'] = self.config.get_bool('gopher64_emulate_vru')
        if (default_profile := input_config['input_profiles'].get('default')) is not None:
            default_profile['inputs'][-1] = [None, None]

        assignments: list[str | None] = [None] * 4
        for pad in self.controllers:
            if pad.type == 'joystick' and pad.device_path and 1 <= pad.player_number <= len(assignments):
                assignments[pad.player_number - 1] = pad.device_path
                _set_controller_profile(
                    input_config,
                    pad,
                    force_n64=self.config.get_str(f'gopher64-controller{pad.player_number}', 'detect') == 'n64',
                )

        if any(assignments):
            input_config['controller_assignment'] = assignments
            input_config['controller_enabled'] = [
                index == 0 or path is not None for index, path in enumerate(assignments)
            ]

        with atomic_write(config_path) as temp_path:
            temp_path.write_text(json.dumps(config, indent=2) + '\n', encoding='utf-8')

        self._write_retroachievements_config()
        return command
