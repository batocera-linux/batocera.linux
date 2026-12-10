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

from batocera_common.configparser import CaseSensitiveConfigParser
from batocera_common.dataclasses import cached_dataclass, cached_property
from batocera_common.paths import BIOS, CACHE, CHEATS, CONFIGS, SCREENSHOTS
from batocera_launch import Command, Emulator, HotkeysContext, state_manager
from batocera_launch.devices.gun import Gun

_BINARY: Final = Path('/usr/bin/arcadeduck/arcadeduck-qt')

_PORTS: Final = 4

# MAME's batocera layout: south, east, west, north, then the shoulders and triggers;
# ArcadeDuck widens a +axis to the full axis for steering, guns and trackballs
_PAD_BINDINGS: Final = {
    'Up': 'DPadUp',
    'Down': 'DPadDown',
    'Left': 'DPadLeft',
    'Right': 'DPadRight',
    'Button1': 'A',
    'Button2': 'B',
    'Button3': 'X',
    'Button4': 'Y',
    'Button5': 'LeftShoulder',
    'Button6': 'RightShoulder',
    'Button7': '+LeftTrigger',
    'Button8': '+RightTrigger',
    'Coin': 'Back',
    'Start': 'Start',
    'Trigger': 'A',
    'Reload': 'B',
    'GearUp': 'RightShoulder',
    'GearDown': 'LeftShoulder',
    'View': 'Y',
    'Steering': '+LeftX',
    'Accelerator': '+RightTrigger',
    'Brake': '+LeftTrigger',
    'GunX': '+LeftX',
    'GunY': '+LeftY',
    'TrackballX': '+LeftX',
    'TrackballY': '+LeftY',
    'LeftStickX': '+LeftX',
    'LeftStickY': '+LeftY',
    'RightStickX': '+RightX',
    'RightStickY': '+RightY',
    'Punch': 'A',
    'Horn': 'X',
    'MusicPrevious': 'DPadLeft',
    'MusicNext': 'DPadRight',
    'Effect': 'DPadUp',
    'VEFX': 'DPadDown',
    'Sensor': 'DPadDown',
    'SelectUp': '-RightY',
    'SelectDown': '+RightY',
    'SelectLeft': '-RightX',
    'SelectRight': '+RightX',
    'Enter': 'RightShoulder',
    'Select': '+RightTrigger',
}

# the left stick moves as well as the d-pad
_PAD_STICK_BINDINGS: Final = {
    'Up': '-LeftY',
    'Down': '+LeftY',
    'Left': '-LeftX',
    'Right': '+LeftX',
}

# evdev raw input buttons: the five mouse buttons, then BTN_1.. from Button5
_GUN_BINDINGS: Final = {
    'Trigger': 'left',
    'Reload': 'right',
    'Start': 'middle',
    'Coin': '1',
    'Button1': '2',
}
_GUN_BUTTON_INDEX: Final = {
    'left': 0,
    'right': 1,
    'middle': 2,
    **{str(number): 4 + number for number in range(1, 9)},
}

_HOTKEYS: Final = {
    'OpenPauseMenu': 'Keyboard/F7',
    'Reset': 'Keyboard/F6',
    'LoadSelectedSaveState': 'Keyboard/F1',
    'SaveSelectedSaveState': 'Keyboard/F2',
    'SelectPreviousSaveStateSlot': 'Keyboard/F3',
    'SelectNextSaveStateSlot': 'Keyboard/F4',
    'Screenshot': 'Keyboard/F10',
}

# the save state manager's keys for each slot
_STATE_SLOTS: Final = range(1, 11)


def _add_binding(config: CaseSensitiveConfigParser, section: str, key: str, binding: str, /) -> None:
    # ArcadeDuck reads a repeated key as one more binding of the same input;
    # configparser can't write a key twice, hence the newline
    current = config.get(section, key, fallback='')
    config.set(section, key, f'{current}\n{key} = {binding}' if current else binding)


def _raw_input_device(gun: Gun, /) -> tuple[str, str]:
    identifier = f'RawInput:{gun.node}'
    return identifier, f'RawInput-{identifier.encode().hex()}'


@cached_dataclass
class ArcadeDuck(Emulator):
    needs_sdl_game_controller_config = True

    @cached_property
    def hotkeygen_context(self) -> HotkeysContext:
        return {
            'name': 'arcadeduck',
            'keys': {
                'exit': ['KEY_LEFTALT', 'KEY_F4'],
                'menu': 'KEY_F7',
                'pause': 'KEY_F7',
                'reset': 'KEY_F6',
                'previous_slot': 'KEY_F3',
                'next_slot': 'KEY_F4',
                'screenshot': 'KEY_F10',
            },
        }

    def _write_settings(self) -> None:
        settings = CaseSensitiveConfigParser(interpolation=None, strict=False)
        settings_path = self.config_dir / 'settings.ini'
        if settings_path.exists():
            settings.read(settings_path)

        for section in ('Main', 'AutoUpdater', 'BIOS', 'GPU', 'Display', 'InputSources', 'Folders', 'Hotkeys'):
            if not settings.has_section(section):
                settings.add_section(section)

        ## [Main]
        settings.set('Main', 'SettingsVersion', '3')
        settings.set('Main', 'SetupWizardIncomplete', 'false')
        settings.set('Main', 'InhibitScreensaver', 'true')
        settings.set('Main', 'StartPaused', 'false')
        settings.set('Main', 'StartFullscreen', 'true')
        settings.set('Main', 'PauseOnFocusLoss', 'false')
        settings.set('Main', 'ConfirmPowerOff', 'false')
        settings.set('Main', 'EnableDiscordPresence', 'false')
        settings.set('Main', 'SaveStateOnExit', self.config.get_bool('autosave', return_values=('true', 'false')))

        settings.set('AutoUpdater', 'CheckAtStartup', 'false')

        ## [BIOS]
        # the board BIOS sets (coh1000c.zip, namcoc76.zip, konamigv.zip...)
        settings.set('BIOS', 'SearchDirectory', str(BIOS))

        ## [GPU]
        settings.set('GPU', 'Renderer', self.config.get('arcadeduck_renderer', 'OpenGL'))
        settings.set('GPU', 'ResolutionScale', self.config.get('arcadeduck_resolution_scale', '1'))
        settings.set('GPU', 'TextureFilter', self.config.get('arcadeduck_texture_filtering', 'Nearest'))

        ## [Display]
        settings.set('Display', 'AspectRatio', self.config.get('arcadeduck_ratio', 'Auto (Game Native)'))
        settings.set('Display', 'Scaling', self.config.get('arcadeduck_scaling', 'BilinearSmooth'))
        settings.set('Display', 'VerticalRotation', self.config.get('arcadeduck_rotation', 'Normal'))
        settings.set('Display', 'VSync', self.config.get('arcadeduck_vsync', 'true'))
        settings.set('Display', 'ShowOSDMessages', self.config.get('arcadeduck_osd', 'false'))
        if self.config.get('arcadeduck_ratio') == 'Stretch To Fill':
            self.config['bezel'] = 'none'

        ## [InputSources]
        settings.set('InputSources', 'SDL', 'true')
        settings.set('InputSources', 'SDLControllerEnhancedMode', 'false')

        ## [Folders]
        # paths are relative to the config directory; ArcadeDuck doesn't create their parents
        saves_dir = self.saves_dir / 'arcadeduck'
        for directory in (
            CACHE / 'arcadeduck',
            SCREENSHOTS,
            CHEATS / 'arcadeduck',
            saves_dir / 'states',
            saves_dir / 'nvram',
            saves_dir / 'prints',
        ):
            directory.mkdir(parents=True, exist_ok=True)
        settings.set('Folders', 'Cache', '../../cache/arcadeduck')
        settings.set('Folders', 'Screenshots', '../../../screenshots')
        saves = f'../../../saves/{self.system}/arcadeduck'
        settings.set('Folders', 'SaveStates', f'{saves}/states')
        settings.set('Folders', 'NVRAM', f'{saves}/nvram')
        settings.set('Folders', 'Prints', f'{saves}/prints')
        settings.set('Folders', 'Cheats', '../../../cheats/arcadeduck')

        ## [Hotkeys]
        for hotkey, key in _HOTKEYS.items():
            settings.set('Hotkeys', hotkey, key)
        for slot in _STATE_SLOTS:
            settings.remove_option('Hotkeys', f'LoadGameState{slot}')
            settings.remove_option('Hotkeys', f'SaveGameState{slot}')
            settings.set('Hotkeys', f'LoadGameStateSlot{slot}', f'Keyboard/Control & Keyboard/F{slot}')
            settings.set('Hotkeys', f'SaveGameStateSlot{slot}', f'Keyboard/Control & Keyboard/Shift & Keyboard/F{slot}')

        self._write_controls(settings)

        settings_path.parent.mkdir(parents=True, exist_ok=True)
        with settings_path.open('w') as config_file:
            settings.write(config_file)

    def _write_controls(self, settings: CaseSensitiveConfigParser, /) -> None:
        for section in ('ArcadeOperator', *(f'ArcadeControllerPort{port}' for port in range(1, _PORTS + 1))):
            if settings.has_section(section):
                settings.remove_section(section)
            settings.add_section(section)

        pads = self.controllers[:_PORTS]
        if pads:
            # service on the left stick click and test on the right, as the other arcade systems
            panel = f'SDL-{pads[0].index}'
            _add_binding(settings, 'ArcadeOperator', 'Service', f'{panel}/LeftStick')
            _add_binding(settings, 'ArcadeOperator', 'Test', f'{panel}/RightStick')
        _add_binding(settings, 'ArcadeOperator', 'Service', 'Keyboard/F9')
        _add_binding(settings, 'ArcadeOperator', 'Test', 'Keyboard/F11')

        for port, pad in enumerate(pads, start=1):
            section = f'ArcadeControllerPort{port}'
            sdl = f'SDL-{pad.index}'
            for key, binding in _PAD_BINDINGS.items():
                _add_binding(settings, section, key, f'{sdl}/{binding}')
            for key, binding in _PAD_STICK_BINDINGS.items():
                _add_binding(settings, section, key, f'{sdl}/{binding}')

        if not (self.config.use_guns and self.guns):
            return

        crosshair = self.config.get_bool('arcadeduck_crosshair', self.guns_need_crosses)
        for port, gun in enumerate(self.guns[:_PORTS], start=1):
            section = f'ArcadeControllerPort{port}'
            identifier, device = _raw_input_device(gun)
            settings.set(section, 'InputMode', 'NativeRawInputDevice')
            settings.set(section, 'PhysicalDevice', identifier)
            settings.set(section, 'CrosshairEnabled', 'true' if crosshair else 'false')
            for key in ('Trigger', 'Reload', 'GunX', 'GunY'):
                settings.remove_option(section, key)
            for key, button in _GUN_BINDINGS.items():
                if button in gun.buttons:
                    _add_binding(settings, section, key, f'{device}/Button{_GUN_BUTTON_INDEX[button]}')

    @property
    def _set_name(self) -> str:
        # a G-Net CHD is named after its disk, not the set; MAME keeps it in a folder named after the set
        if self.rom.suffix.lower() == '.chd' and self.rom.parent != self.roms_dir:
            return self.rom.parent.name
        return self.rom.stem

    def _release_game_controls(self) -> None:
        # ArcadeDuck copies the controls into a game's own settings on its first launch and prefers
        # them from then on; turn that off so the controls written above always apply
        game_path = self.config_dir / 'gamesettings' / f'{self._set_name}.ini'
        game = CaseSensitiveConfigParser(interpolation=None, strict=False)
        if game_path.exists():
            game.read(game_path)

        for port in range(1, _PORTS + 1):
            game.remove_section(f'ArcadeControllerPort{port}')
        if not game.has_section('ArcadeProfiles'):
            game.add_section('ArcadeProfiles')
        game.set('ArcadeProfiles', 'UseGameSettingsForArcadeInput', 'false')
        game.set('ArcadeProfiles', 'GameSettingsInitialized', 'true')

        game_path.parent.mkdir(parents=True, exist_ok=True)
        with game_path.open('w') as game_file:
            game.write(game_file)

    async def configure(self) -> Command:
        self._write_settings()
        self._release_game_controls()

        return Command(
            [_BINARY, '-nogui', '-fullscreen', *state_manager(self.config).boot_args, '--', self.rom],
            env={
                'XDG_CONFIG_HOME': CONFIGS,
                'QT_QPA_PLATFORM': 'wayland' if self.wayland_session else 'xcb',
                'SDL_JOYSTICK_HIDAPI': '0',
                **dict(Gun.get_envs_for_lightguns_sorting(self.guns)),
            },
        )
