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

import logging
import re
import shutil
import time
from pathlib import Path
from typing import Final

from batocera_common.configparser import CaseSensitiveConfigParser
from batocera_common.dataclasses import cached_dataclass, cached_property
from batocera_common.paths import BIOS, CACHE, CONFIGS, ROMS, SAVES
from batocera_common.vulkan import get_vulkan_info
from batocera_launch import (
    Command,
    Controllers,
    DeviceInfoMapping,
    Emulator,
    Guns,
    HotkeysContext,
    SystemConfig,
    get_device_info,
    guns_need_crosses,
)
from batocera_launch.paths import DATAINIT_DIR, configure_emulator

_logger = logging.getLogger(__name__)

_PCSX2X6_BIN_DIR: Final = Path('/usr/pcsx2x6/bin')
_PCSX2X6_RESOURCES_DIR: Final = _PCSX2X6_BIN_DIR / 'resources'
_PCSX2X6_BIOS: Final = BIOS / 'namco2x6'
_PCSX2X6_MEMCARDS: Final = SAVES / 'namco2x6' / 'pcsx2x6'

_EVDEV_POINTER_PROPERTIES: Final = (
    'ID_INPUT_MOUSE',
    'ID_INPUT_TOUCHPAD',
    'ID_INPUT_TOUCHSCREEN',
    'ID_INPUT_TABLET',
    'ID_INPUT_GUN',
)
_EVDEV_MAX_POINTERS: Final = 8
_EVDEV_BUTTONS: Final = {
    'left': 'LeftButton',
    'right': 'RightButton',
    'middle': 'MiddleButton',
    **{str(n): f'Button{4 + n}' for n in range(1, 9)},
}


def _gfx_ratio_from_config(config: SystemConfig) -> str:
    # 2: 4:3 ; 1: 16:9
    ratio = config.get('pcsx2x6_ratio')
    if ratio == '16:9':
        return '16:9'
    if ratio == 'Stretch':
        return 'Stretch'
    return '4:3'


@cached_dataclass
class Pcsx2x6(Emulator):
    needs_sdl_controller_db = True
    needs_sdl_game_controller_config = True

    @cached_property
    def config_dir(self) -> Path:
        # kept as the historical mixed-case name for on-disk config compatibility;
        # self.name would give the lowercase package name ("pcsx2x6") instead.
        return CONFIGS / 'PCSX2x6'

    @cached_property
    def sdl_controller_db_path(self) -> Path:
        return self.config_dir / 'game_controller_db.txt'

    @cached_property
    def hotkeygen_context(self) -> HotkeysContext:
        return {
            'name': 'pcsx2x6',
            'keys': {
                'exit': 'KEY_F10',
                'menu': 'KEY_ESC',
                'pause': 'KEY_ESC',
                'save_state': 'KEY_F1',
                'restore_state': 'KEY_F3',
                'previous_slot': ['KEY_LEFTSHIFT', 'KEY_F2'],
                'next_slot': 'KEY_F2',
                'coin': 'KEY_F12',
            },
        }

    @cached_property
    def in_game_ratio(self) -> float:
        config_ratio = _gfx_ratio_from_config(self.config)
        if config_ratio == '16:9' or (
            config_ratio == 'Stretch' and self.resolution.width / float(self.resolution.height) > ((16.0 / 9.0) - 0.1)
        ):
            return 16 / 9
        return 4 / 3

    @cached_property
    def rom_ini(self) -> CaseSensitiveConfigParser | None:
        acgame = CaseSensitiveConfigParser(interpolation=None, strict=False)

        try:
            acgame.read(self.rom, encoding='utf-8')
        except Exception as e:
            _logger.warning('Could not read %s: %s', self.rom, e)
            return None

        return acgame

    @cached_property
    def rom_gameid(self) -> str:
        if self.rom_ini is None:
            return ''

        return self.rom_ini.get('game', 'gameid', fallback='')

    @cached_property
    def rom_data_subdir(self) -> str:
        if self.rom_ini is None:
            return self.rom_gameid

        return self.rom_ini.get('data', 'subdir', fallback=self.rom_gameid)

    @cached_property
    def rom_data_dongle_source(self) -> Path | None:
        if self.rom_ini is None:
            return None

        name = self.rom_ini.get('data', 'dongle', fallback=f'{self.rom_gameid}.ps2')
        return self.rom.parent / self.rom_data_subdir / name

    @cached_property
    def rom_sram(self) -> Path | None:
        if self.rom_ini is None:
            return None

        return self.rom.parent / self.rom_data_subdir / self.rom_ini.get('data', 'sram', fallback='sram.bin')

    def precalibrate_guns(self) -> None:
        if self.system != 'namco2x6':
            return

        src = self.gun_precalibration_dir / self.rom.stem / 'sram.bin'

        if self.rom_sram is not None and src.exists() and not self.rom_sram.exists():
            self.rom_sram.parent.mkdir(parents=True, exist_ok=True)
            src.copy(self.rom_sram)

    async def configure(self) -> Command:
        pcsx2_patches = _PCSX2X6_BIOS / 'patches.zip'

        # Remove older config files if present
        inis_dir = self.config_dir / 'inis'
        for filename in ('PCSX2_ui.ini', 'PCSX2_vm.ini', 'GS.ini'):
            (inis_dir / filename).unlink(missing_ok=True)

        # Config files
        _configure_reg(self.config_dir)
        await _configure_ini(
            self.config_dir, self.config, self.rom, self.controllers, self.guns, self.wheels, self.bezel
        )
        _configure_audio(self.config_dir)

        if (dongle_source := self.rom_data_dongle_source) is not None and dongle_source.exists():
            # pcsx2x6 only looks for the dongle in its memory card folder
            _PCSX2X6_MEMCARDS.mkdir(parents=True, exist_ok=True)
            shutil.copy(dongle_source, _PCSX2X6_MEMCARDS / dongle_source.name)

        command_array: list[str | Path] = (
            ['/usr/pcsx2x6/bin/pcsx2x6-qt']
            if configure_emulator(self.rom)
            else ['/usr/pcsx2x6/bin/pcsx2x6-qt', '-nogui', self.rom]
        )

        with Path('/proc/cpuinfo').open() as cpuinfo:
            if not re.search(r'^flags\s*:.*\ssse4_1\W', cpuinfo.read(), re.MULTILINE):
                _logger.warning(
                    'CPU does not support SSE4.1 which is required by pcsx2x6. '
                    'The emulator will likely crash with SIGILL (illegal instruction).'
                )

        # ensure we have the patches.zip file to avoid message.
        pcsx2_patches.parent.mkdir(parents=True, exist_ok=True)
        if not pcsx2_patches.exists():
            shutil.copy(DATAINIT_DIR / 'bios' / 'namco2x6' / 'patches.zip', pcsx2_patches)

        # state_slot option
        if state_filename := self.config.get('state_filename'):
            command_array.extend(['-statefile', state_filename])

        if state_slot := self.config.get_str('state_slot'):
            command_array.extend(['-stateindex', state_slot])

        return Command(
            command_array,
            env={'XDG_CONFIG_HOME': CONFIGS},
        )


def _configure_reg(config_directory: Path) -> None:
    config_directory.mkdir(parents=True, exist_ok=True)
    with (config_directory / 'PCSX2-reg.ini').open('w') as f:
        f.write('DocumentsFolderMode=User\n')
        f.write(f'CustomDocumentsFolder={_PCSX2X6_BIN_DIR}\n')
        f.write('UseDefaultSettingsFolder=enabled\n')
        f.write(f'SettingsFolder={config_directory / "inis"}\n')
        f.write(f'Install_Dir={_PCSX2X6_BIN_DIR}\n')
        f.write('RunWizard=0\n')


def _evdev_pointer_slots() -> dict[str, int]:
    import pyudev

    nodes = [
        device.device_node
        for device in pyudev.Context().list_devices(subsystem='input')
        if device.device_node is not None
        and device.device_node.startswith('/dev/input/event')
        and any(device.properties.get(name, '').startswith('1') for name in _EVDEV_POINTER_PROPERTIES)
    ]
    return {node: slot for slot, node in enumerate(nodes[:_EVDEV_MAX_POINTERS])}


def _add_binding(config: CaseSensitiveConfigParser, section: str, key: str, binding: str) -> None:
    # pcsx2x6 reads a repeated key as one more binding of the same input;
    # configparser can't write a key twice, hence the newline
    current = config.get(section, key, fallback='')
    config.set(section, key, f'{current}\n{key} = {binding}' if current else binding)


def _configure_audio(config_directory: Path) -> None:
    config_file_name = config_directory / 'inis' / 'spu2-x.ini'
    config_file_name.parent.mkdir(parents=True, exist_ok=True)

    # Keep the custom files
    if config_file_name.exists():
        return

    with config_file_name.open('w') as f:
        f.write('[MIXING]\n')
        f.write('Interpolation=1\n')
        f.write('Disable_Effects=0\n')
        f.write('[OUTPUT]\n')
        f.write('Output_Module=SDLAudio\n')
        f.write('[PORTAUDIO]\n')
        f.write('HostApi=ALSA\n')
        f.write('Device=default\n')
        f.write('[SDL]\n')
        f.write('HostApi=alsa\n')


async def _configure_ini(
    config_directory: Path,
    config: SystemConfig,
    rom: Path,
    controllers: Controllers,
    guns: Guns,
    wheels: DeviceInfoMapping,
    bezel: str | None,
) -> None:
    config_file_name = config_directory / 'inis' / 'PCSX2.ini'

    config_file_name.parent.mkdir(parents=True, exist_ok=True)

    if not config_file_name.is_file():
        with config_file_name.open('w') as f:
            f.write('[UI]\n')

    pcsx2x6_ini_config = CaseSensitiveConfigParser(interpolation=None, strict=False)

    if config_file_name.is_file():
        pcsx2x6_ini_config.read(config_file_name)

    ## [UI]
    if not pcsx2x6_ini_config.has_section('UI'):
        pcsx2x6_ini_config.add_section('UI')

    # set the settings we want always enabled
    pcsx2x6_ini_config.set('UI', 'SettingsVersion', '1')
    pcsx2x6_ini_config.set('UI', 'InhibitScreensaver', 'true')
    pcsx2x6_ini_config.set('UI', 'ConfirmShutdown', 'false')
    pcsx2x6_ini_config.set('UI', 'StartPaused', 'false')
    pcsx2x6_ini_config.set('UI', 'PauseOnFocusLoss', 'false')
    pcsx2x6_ini_config.set('UI', 'StartFullscreen', 'true')
    pcsx2x6_ini_config.set('UI', 'HideMouseCursor', 'true')
    pcsx2x6_ini_config.set('UI', 'RenderToSeparateWindow', 'false')
    pcsx2x6_ini_config.set('UI', 'HideMainWindowWhenRunning', 'true')
    pcsx2x6_ini_config.set('UI', 'DoubleClickTogglesFullscreen', 'false')

    # clear to not have the window anywhere when switching from multi to single screen and vice and versa
    for opt in ('MainWindowGeometry', 'MainWindowState', 'DisplayWindowGeometry'):
        if pcsx2x6_ini_config.has_section('UI') and pcsx2x6_ini_config.has_option('UI', opt):
            pcsx2x6_ini_config.remove_option('UI', opt)

    ## [Folders]
    if not pcsx2x6_ini_config.has_section('Folders'):
        pcsx2x6_ini_config.add_section('Folders')

    # remove inconsistent SaveStates casing if it exists
    pcsx2x6_ini_config.remove_option('Folders', 'SaveStates')

    # set the folders we want
    pcsx2x6_ini_config.set('Folders', 'Bios', '../../../bios/namco2x6')
    pcsx2x6_ini_config.set('Folders', 'Snapshots', '../../../screenshots')
    pcsx2x6_ini_config.set('Folders', 'Savestates', '../../../saves/namco2x6/pcsx2x6/sstates')
    pcsx2x6_ini_config.set('Folders', 'MemoryCards', '../../../saves/namco2x6/pcsx2x6')
    pcsx2x6_ini_config.set('Folders', 'Logs', '../../logs')
    pcsx2x6_ini_config.set('Folders', 'Cheats', '../../../cheats/namco2x6')
    pcsx2x6_ini_config.set('Folders', 'CheatsWS', '../../../cheats/namco2x6/cheats_ws')
    pcsx2x6_ini_config.set('Folders', 'CheatsNI', '../../../cheats/namco2x6/cheats_ni')
    pcsx2x6_ini_config.set('Folders', 'Cache', '../../cache/namco2x6')
    pcsx2x6_ini_config.set('Folders', 'Textures', 'textures')
    pcsx2x6_ini_config.set('Folders', 'InputProfiles', 'inputprofiles')
    pcsx2x6_ini_config.set('Folders', 'Videos', '../../../saves/namco2x6/pcsx2x6/videos')

    # create cache folder
    (CACHE / 'namco2x6').mkdir(parents=True, exist_ok=True)

    ## [EmuCore]
    if not pcsx2x6_ini_config.has_section('EmuCore'):
        pcsx2x6_ini_config.add_section('EmuCore')

    # set the settings we want always enabled
    pcsx2x6_ini_config.set('EmuCore', 'EnableDiscordPresence', 'false')

    # Cheats
    # pcsx2x6_ini_config.set('EmuCore', 'EnableCheats', config.get('pcsx2x6_cheats', 'false'))

    # Widescreen Patches
    # pcsx2x6_ini_config.set('EmuCore', 'EnableWideScreenPatches', config.get('pcsx2x6_EnableWideScreenPatches', 'false'))

    # No-interlacing Patches
    # pcsx2x6_ini_config.set('EmuCore', 'EnableNoInterlacingPatches', config.get('pcsx2x6_interlacing_patches', 'false'))

    ## [Achievements]
    if not pcsx2x6_ini_config.has_section('Achievements'):
        pcsx2x6_ini_config.add_section('Achievements')
    pcsx2x6_ini_config.set('Achievements', 'Enabled', 'false')
    if config.get_bool('retroachievements'):
        username = config.get('retroachievements.username', '')
        token = config.get('retroachievements.token', '')
        pcsx2x6_ini_config.set('Achievements', 'Enabled', 'true')
        pcsx2x6_ini_config.set('Achievements', 'Username', username)
        pcsx2x6_ini_config.set('Achievements', 'Token', token)
        pcsx2x6_ini_config.set('Achievements', 'LoginTimestamp', str(int(time.time())))
        pcsx2x6_ini_config.set(
            'Achievements',
            'ChallengeMode',
            config.get_bool('retroachievements.hardcore', return_values=('true', 'false')),
        )
        pcsx2x6_ini_config.set(
            'Achievements',
            'Overlays',
            config.get_bool('retroachievements.challenge_indicators', return_values=('true', 'false')),
        )
        for key in ('LeaderboardNotifications', 'LBOverlays'):
            pcsx2x6_ini_config.set(
                'Achievements',
                key,
                config.get_bool('retroachievements.leaderboards', return_values=('true', 'false')),
            )
        pcsx2x6_ini_config.set(
            'Achievements', 'EncoreMode', config.get_bool('retroachievements.encore', return_values=('true', 'false'))
        )
        pcsx2x6_ini_config.set(
            'Achievements',
            'UnofficialTestMode',
            config.get_bool('retroachievements.unofficial', return_values=('true', 'false')),
        )
    # set other settings
    pcsx2x6_ini_config.set('Achievements', 'Notifications', 'true')
    pcsx2x6_ini_config.set('Achievements', 'SoundEffects', 'true')

    ## [Filenames]
    if not pcsx2x6_ini_config.has_section('Filenames'):
        pcsx2x6_ini_config.add_section('Filenames')

    # Read rom metadata/info file to find the platform value
    platform = '256'
    if rom.is_file():
        try:
            with rom.open('r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    cleaned = line.strip()
                    if cleaned.startswith('platform'):
                        parts = [p.strip() for p in cleaned.split('=', 1)]
                        if len(parts) == 2 and parts[0] == 'platform':
                            platform = parts[1]
                            break
        except Exception as e:
            _logger.warning('Could not read platform from ROM file %s: %s', rom, e)

    # Use r27v1602f.7d for 246 platform, default to r27v1602f.8g (for 256 or others)
    bios_file = 'r27v1602f.7d' if platform == '246' else 'r27v1602f.8g'
    pcsx2x6_ini_config.set('Filenames', 'BIOS', bios_file)

    ## [EMUCORE/GS]
    if not pcsx2x6_ini_config.has_section('EmuCore/GS'):
        pcsx2x6_ini_config.add_section('EmuCore/GS')

    ## [EMUCORE/Speedhacks]
    if not pcsx2x6_ini_config.has_section('EmuCore/Speedhacks'):
        pcsx2x6_ini_config.add_section('EmuCore/Speedhacks')

    # Renderer
    renderer = config.get('pcsx2x6_gfxbackend', '-1')
    vulkan_info = await get_vulkan_info()
    if renderer == '14' and not vulkan_info:
        _logger.debug('Vulkan driver is not available on the system. Falling back to Automatic')
        renderer = '-1'
    if renderer == '14' and vulkan_info:
        if discrete_gpu := vulkan_info.active_discrete_gpu:
            _logger.debug('A discrete GPU is available on the system. We will use that for performance')
            if discrete_gpu.name:
                _logger.debug('Using Discrete GPU Name: %s for PCSX2x6', discrete_gpu.name)
                pcsx2x6_ini_config.set('EmuCore/GS', 'Adapter', discrete_gpu.name)
            else:
                _logger.debug("Couldn't get discrete GPU Name")
                pcsx2x6_ini_config.set('EmuCore/GS', 'Adapter', '(Default)')
        else:
            _logger.debug('Discrete GPU is not available on the system. Using default.')
            pcsx2x6_ini_config.set('EmuCore/GS', 'Adapter', '(Default)')
    pcsx2x6_ini_config.set('EmuCore/GS', 'Renderer', renderer)

    # Ratio: 4:3 under a bezel, Auto widens progressive games to 3:2 behind its sides
    default_ratio = '4:3' if bezel is not None else 'Auto 4:3/3:2'
    pcsx2x6_ini_config.set('EmuCore/GS', 'AspectRatio', config.get('pcsx2x6_ratio', default_ratio))

    # Vsync
    pcsx2x6_ini_config.set('EmuCore/GS', 'VsyncEnable', config.get('pcsx2x6_vsync', '0'))

    # Resolution
    pcsx2x6_ini_config.set('EmuCore/GS', 'upscale_multiplier', config.get('pcsx2x6_resolution', '1'))

    # FXAA
    pcsx2x6_ini_config.set('EmuCore/GS', 'fxaa', config.get('pcsx2x6_fxaa', 'false'))

    # FMV Ratio
    pcsx2x6_ini_config.set('EmuCore/GS', 'FMVAspectRatioSwitch', config.get('pcsx2x6_fmv_ratio', 'Off'))

    # Mipmapping
    # Upstream split the old tri-state "mipmap_hw" int setting (Off/Basic/Full) into two
    # independent bools: "hw_mipmap" (hardware-renderer mip generation) and "mipmap" (use the
    # PS2's own real mip data, mainly relevant to the software renderer). Preserve the original
    # 3-way intent across both keys: Off -> both false, Basic -> hw generated only,
    # Full -> both (use real PS2 data, still enabling hw mip generation as a fallback).
    mipmapping = config.get('pcsx2x6_mipmapping', '2')
    pcsx2x6_ini_config.set('EmuCore/GS', 'hw_mipmap', 'false' if mipmapping == '0' else 'true')
    pcsx2x6_ini_config.set('EmuCore/GS', 'mipmap', 'true' if mipmapping == '2' else 'false')

    # Trilinear Filtering
    pcsx2x6_ini_config.set('EmuCore/GS', 'TriFilter', config.get('pcsx2x6_trilinear_filtering', '-1'))

    # Anisotropic Filtering
    pcsx2x6_ini_config.set('EmuCore/GS', 'MaxAnisotropy', config.get('pcsx2x6_anisotropic_filtering', '0'))

    # Dithering
    pcsx2x6_ini_config.set('EmuCore/GS', 'dithering_ps2', config.get('pcsx2x6_dithering', '2'))

    # Texture Preloading
    pcsx2x6_ini_config.set('EmuCore/GS', 'texture_preloading', config.get('pcsx2x6_texture_loading', '2'))

    # Deinterlacing
    pcsx2x6_ini_config.set('EmuCore/GS', 'deinterlace_mode', config.get('pcsx2x6_deinterlacing', '0'))

    # Anti-Blur
    pcsx2x6_ini_config.set('EmuCore/GS', 'pcrtc_antiblur', config.get('pcsx2x6_blur', 'true'))

    # Integer Scaling
    pcsx2x6_ini_config.set('EmuCore/GS', 'IntegerScaling', config.get('pcsx2x6_scaling', 'false'))

    # Blending Accuracy
    pcsx2x6_ini_config.set('EmuCore/GS', 'accurate_blending_unit', config.get('pcsx2x6_blending', '1'))

    # Texture Filtering
    pcsx2x6_ini_config.set('EmuCore/GS', 'filter', config.get('pcsx2x6_texture_filtering', '2'))

    # Bilinear Filtering
    pcsx2x6_ini_config.set('EmuCore/GS', 'linear_present_mode', config.get('pcsx2x6_bilinear_filtering', '1'))

    # Load Texture Replacements
    # pcsx2x6_ini_config.set('EmuCore/GS', 'LoadTextureReplacements', config.get('pcsx2x6_texture_replacements', 'false'))

    # OSD messages
    osd_enabled = config.get('pcsx2x6_osd_messages', 'true')

    # OSD Messages Position
    pcsx2x6_ini_config.set(
        'EmuCore/GS',
        'OsdMessagesPos',
        '0' if osd_enabled == 'false' else config.get('pcsx2x6_osd_messages_position', '2'),
    )

    # OSD Performance Position
    pcsx2x6_ini_config.set('EmuCore/GS', 'OsdPerformancePos', config.get('pcsx2x6_osd_performance_position', '0'))

    # Crop Overscan
    crop_overscan = '3' if config.get_bool('pcsx2x6_crop_overscan') else '0'

    pcsx2x6_ini_config.set('EmuCore/GS', 'CropLeft', crop_overscan)
    pcsx2x6_ini_config.set('EmuCore/GS', 'CropTop', crop_overscan)
    pcsx2x6_ini_config.set('EmuCore/GS', 'CropRight', crop_overscan)
    pcsx2x6_ini_config.set('EmuCore/GS', 'CropBottom', crop_overscan)

    # TV Shader
    pcsx2x6_ini_config.set('EmuCore/GS', 'TVShader', config.get('pcsx2x6_shaderset', '0'))

    pcsx2x6_ini_config.set(
        'EmuCore', 'AutoIncrementSlot', config.get_bool('incrementalsavestates', True, return_values=('true', 'false'))
    )

    pcsx2x6_ini_config.set(
        'EmuCore', 'SaveStateOnShutdown', config.get_bool('autosave', return_values=('true', 'false'))
    )

    # VU thread speedhack
    pcsx2x6_ini_config.set(
        'EmuCore/Speedhacks', 'vuThread', config.get_bool('pcsx2x6_vuthread', return_values=('true', 'false'))
    )

    # EE Cycle Rate speedhack
    pcsx2x6_ini_config.set('EmuCore/Speedhacks', 'EECycleRate', config.get('pcsx2x6_eecyclerate', '0'))

    ## [InputSources]
    if not pcsx2x6_ini_config.has_section('InputSources'):
        pcsx2x6_ini_config.add_section('InputSources')

    pcsx2x6_ini_config.set('InputSources', 'Keyboard', 'true')
    pcsx2x6_ini_config.set('InputSources', 'Mouse', 'true')
    pcsx2x6_ini_config.set('InputSources', 'SDL', 'true')
    pcsx2x6_ini_config.set('InputSources', 'Evdev', 'true' if guns else 'false')
    pcsx2x6_ini_config.remove_section('Evdev')

    ## [Hotkeys]
    if not pcsx2x6_ini_config.has_section('Hotkeys'):
        pcsx2x6_ini_config.add_section('Hotkeys')

    pcsx2x6_ini_config.set('Hotkeys', 'ToggleFullscreen', 'Keyboard/Alt & Keyboard/Return')
    pcsx2x6_ini_config.set('Hotkeys', 'CycleAspectRatio', 'Keyboard/F6')
    pcsx2x6_ini_config.set('Hotkeys', 'CycleInterlaceMode', 'Keyboard/F5')
    pcsx2x6_ini_config.set('Hotkeys', 'CycleMipmapMode', 'Keyboard/Insert')
    pcsx2x6_ini_config.set('Hotkeys', 'GSDumpMultiFrame', 'Keyboard/Control & Keyboard/Shift & Keyboard/F8')
    pcsx2x6_ini_config.set('Hotkeys', 'Screenshot', 'Keyboard/F8')
    pcsx2x6_ini_config.set('Hotkeys', 'GSDumpSingleFrame', 'Keyboard/Shift & Keyboard/F8')
    pcsx2x6_ini_config.set('Hotkeys', 'ToggleSoftwareRendering', 'Keyboard/F9')
    pcsx2x6_ini_config.set('Hotkeys', 'ZoomIn', 'Keyboard/Control & Keyboard/Plus')
    pcsx2x6_ini_config.set('Hotkeys', 'ZoomOut', 'Keyboard/Control & Keyboard/Minus')
    pcsx2x6_ini_config.set('Hotkeys', 'InputRecToggleMode', 'Keyboard/Shift & Keyboard/R')
    pcsx2x6_ini_config.set('Hotkeys', 'LoadStateFromSlot', 'Keyboard/F3')
    pcsx2x6_ini_config.set('Hotkeys', 'SaveStateToSlot', 'Keyboard/F1')
    pcsx2x6_ini_config.set('Hotkeys', 'NextSaveStateSlot', 'Keyboard/F2')
    pcsx2x6_ini_config.set('Hotkeys', 'PreviousSaveStateSlot', 'Keyboard/Shift & Keyboard/F2')
    pcsx2x6_ini_config.set('Hotkeys', 'OpenPauseMenu', 'Keyboard/Escape')
    pcsx2x6_ini_config.set('Hotkeys', 'ToggleFrameLimit', 'Keyboard/F4')
    pcsx2x6_ini_config.set('Hotkeys', 'TogglePause', 'Keyboard/Space')
    pcsx2x6_ini_config.set('Hotkeys', 'ToggleSlowMotion', 'Keyboard/Shift & Keyboard/Backtab')
    pcsx2x6_ini_config.set('Hotkeys', 'ToggleTurbo', 'Keyboard/Tab')
    pcsx2x6_ini_config.set('Hotkeys', 'HoldTurbo', 'Keyboard/Period')
    pcsx2x6_ini_config.set('Hotkeys', 'ShutdownVM', 'Keyboard/F10')

    # Clear old USB sections to prevent lingering device configuration values
    for usb_section in ('USB1', 'USB2'):
        if pcsx2x6_ini_config.has_section(usb_section):
            pcsx2x6_ini_config.remove_section(usb_section)

    ## [Pad]
    if not pcsx2x6_ini_config.has_section('Pad'):
        pcsx2x6_ini_config.add_section('Pad')

    pcsx2x6_ini_config.set('Pad', 'MultitapPort1', 'false')
    pcsx2x6_ini_config.set('Pad', 'MultitapPort2', 'false')

    # remove the previous [Padx] sections to avoid phantom controllers
    for section_name in ('Pad1', 'Pad2', 'Pad3', 'Pad4', 'Pad5', 'Pad6', 'Pad7', 'Pad8'):
        if pcsx2x6_ini_config.has_section(section_name):
            pcsx2x6_ini_config.remove_section(section_name)

    # Extract Player 1 and Player 2 controller objects safely
    pad1 = controllers[0] if len(controllers) > 0 else None
    pad2 = controllers[1] if len(controllers) > 1 else None

    p1_sdl = f'SDL-{pad1.index}' if pad1 is not None else 'SDL-0'
    p2_sdl = f'SDL-{pad2.index}' if pad2 is not None else 'SDL-1'

    pcsx2x6_ini_config.set('InputSources', 'SDLControllerEnhancedMode', 'false')

    ## [JVS]
    if not pcsx2x6_ini_config.has_section('JVS'):
        pcsx2x6_ini_config.add_section('JVS')

    jvs_mappings = {
        'TestMode': 'false',
        'VideoVoltage': 'true',
        'MonitorSyncFrequency': 'true',
        'VideoSyncSplit': 'true',
        'SindenBorderEnabled': 'false',
        'SindenBorderMode': '0',
        'SindenBorderThickness': '10',
        # Player 1 controls
        'P1_Up': f'{p1_sdl}/DPadUp',
        'P1_Down': f'{p1_sdl}/DPadDown',
        'P1_Left': f'{p1_sdl}/DPadLeft',
        'P1_Right': f'{p1_sdl}/DPadRight',
        'Tekken_LeftPunch_P1': f'{p1_sdl}/FaceWest',
        'Tekken_RightPunch_P1': f'{p1_sdl}/FaceNorth',
        'Tekken_LeftKick_P1': f'{p1_sdl}/FaceSouth',
        'Tekken_RightKick_P1': f'{p1_sdl}/FaceEast',
        'SoulCal_Horizontal_P1': f'{p1_sdl}/FaceWest',
        'SoulCal_Vertical_P1': f'{p1_sdl}/FaceNorth',
        'SoulCal_Kick_P1': f'{p1_sdl}/FaceEast',
        'SoulCal_Guard_P1': f'{p1_sdl}/FaceSouth',
        'Gundam_Shoot_P1': f'{p1_sdl}/FaceWest',
        'Gundam_Melee_P1': f'{p1_sdl}/FaceNorth',
        'Gundam_Jump_P1': f'{p1_sdl}/FaceSouth',
        'Gundam_Target_P1': f'{p1_sdl}/FaceEast',
        'BloodyRoar_Punch_P1': f'{p1_sdl}/FaceWest',
        'BloodyRoar_Kick_P1': f'{p1_sdl}/FaceSouth',
        'BloodyRoar_Beast_P1': f'{p1_sdl}/FaceEast',
        'BloodyRoar_Block_P1': f'{p1_sdl}/FaceNorth',
        'Fate_Weak_P1': f'{p1_sdl}/FaceWest',
        'Fate_Medium_P1': f'{p1_sdl}/FaceNorth',
        'Fate_Strong_P1': f'{p1_sdl}/FaceEast',
        'Fate_Guard_P1': f'{p1_sdl}/FaceSouth',
        'Kinnikuman_Attack_P1': f'{p1_sdl}/FaceWest',
        'Kinnikuman_ThrowGrab_P1': f'{p1_sdl}/FaceNorth',
        'Kinnikuman_Special_P1': f'{p1_sdl}/FaceEast',
        'Kinnikuman_Guard_P1': f'{p1_sdl}/FaceSouth',
        'PrideGP_LeftPunch_P1': f'{p1_sdl}/FaceWest',
        'PrideGP_RightPunch_P1': f'{p1_sdl}/FaceNorth',
        'PrideGP_LeftKick_P1': f'{p1_sdl}/FaceSouth',
        'PrideGP_RightKick_P1': f'{p1_sdl}/FaceEast',
        'Basara_Weak_P1': f'{p1_sdl}/FaceWest',
        'Basara_Medium_P1': f'{p1_sdl}/FaceNorth',
        'Basara_Strong_P1': f'{p1_sdl}/FaceEast',
        'Basara_Striker_P1': f'{p1_sdl}/FaceSouth',
        'DragonBallZ_Light_P1': f'{p1_sdl}/FaceWest',
        'DragonBallZ_Heavy_P1': f'{p1_sdl}/FaceNorth',
        'DragonBallZ_Guard_P1': f'{p1_sdl}/FaceSouth',
        'DragonBallZ_Jump_P1': f'{p1_sdl}/FaceEast',
        'YuYu_Punch_P1': f'{p1_sdl}/FaceWest',
        'YuYu_Kick_P1': f'{p1_sdl}/FaceNorth',
        'YuYu_Guard_P1': f'{p1_sdl}/FaceSouth',
        'SixButton_LightPunch_P1': f'{p1_sdl}/FaceWest',
        'SixButton_MediumPunch_P1': f'{p1_sdl}/FaceNorth',
        'SixButton_HeavyPunch_P1': f'{p1_sdl}/LeftShoulder',
        'SixButton_LightKick_P1': f'{p1_sdl}/FaceSouth',
        'SixButton_MediumKick_P1': f'{p1_sdl}/FaceEast',
        'SixButton_HeavyKick_P1': f'{p1_sdl}/RightShoulder',
        'SteerLeft': f'{p1_sdl}/-LeftX',
        'SteerRight': f'{p1_sdl}/+LeftX',
        'Gas': f'{p1_sdl}/+RightTrigger',
        'Brake': f'{p1_sdl}/+LeftTrigger',
        'Racing_ShiftUp_P1': f'{p1_sdl}/RightShoulder',
        'Racing_ShiftDown_P1': f'{p1_sdl}/LeftShoulder',
        'Racing_View_P1': f'{p1_sdl}/FaceNorth',
        'BG3_ShiftUp_P1': f'{p1_sdl}/RightShoulder',
        'BG3_ShiftDown_P1': f'{p1_sdl}/LeftShoulder',
        'BG3_View_P1': f'{p1_sdl}/FaceNorth',
        'BG3_Sidebrake_P1': f'{p1_sdl}/FaceWest',
        'BG3_Hazard_P1': f'{p1_sdl}/FaceEast',
        'P1_DonLeft': f'{p1_sdl}/FaceWest',
        'P1_DonRight': f'{p1_sdl}/FaceNorth',
        'P1_KaLeft': f'{p1_sdl}/FaceSouth',
        'P1_KaRight': f'{p1_sdl}/FaceEast',
        'P1_LLeverUp': f'{p1_sdl}/-LeftY',
        'P1_LLeverDown': f'{p1_sdl}/+LeftY',
        'P1_LLeverLeft': f'{p1_sdl}/-LeftX',
        'P1_LLeverRight': f'{p1_sdl}/+LeftX',
        'P1_RLeverUp': f'{p1_sdl}/-RightY',
        'P1_RLeverDown': f'{p1_sdl}/+RightY',
        'P1_RLeverLeft': f'{p1_sdl}/-RightX',
        'P1_RLeverRight': f'{p1_sdl}/+RightX',
        'P1_LTrigger': f'{p1_sdl}/+LeftTrigger',
        'P1_RTrigger': f'{p1_sdl}/+RightTrigger',
        'P1_LButton': f'{p1_sdl}/LeftShoulder',
        'P1_RButton': f'{p1_sdl}/RightShoulder',
        'Smash_TopSpin_P1': f'{p1_sdl}/FaceSouth',
        'Smash_Slice_P1': f'{p1_sdl}/FaceWest',
        'Technic_Activate_P1': f'{p1_sdl}/FaceWest',
        'Technic_Action_P1': f'{p1_sdl}/FaceSouth',
        'Technic_Super_P1': f'{p1_sdl}/FaceEast',
        'Baseball_A_P1': f'{p1_sdl}/FaceSouth',
        'Baseball_B_P1': f'{p1_sdl}/FaceWest',
        'Baseball_C_P1': f'{p1_sdl}/FaceNorth',
        'GundamQuiz_Target_P1': f'{p1_sdl}/FaceEast',
        'GundamQuiz_Shoot_P1': f'{p1_sdl}/FaceWest',
        'GundamQuiz_Melee_P1': f'{p1_sdl}/FaceNorth',
        'GundamQuiz_Jump_P1': f'{p1_sdl}/FaceSouth',
        'Inufuku_1_P1': f'{p1_sdl}/FaceNorth',
        'Inufuku_2_P1': f'{p1_sdl}/FaceSouth',
        'Inufuku_3_P1': f'{p1_sdl}/FaceWest',
        'Inufuku_4_P1': f'{p1_sdl}/FaceEast',
        # Player 2 controls
        'P2_Up': f'{p2_sdl}/DPadUp',
        'P2_Down': f'{p2_sdl}/DPadDown',
        'P2_Left': f'{p2_sdl}/DPadLeft',
        'P2_Right': f'{p2_sdl}/DPadRight',
        'Tekken_LeftPunch_P2': f'{p2_sdl}/FaceWest',
        'Tekken_RightPunch_P2': f'{p2_sdl}/FaceNorth',
        'Tekken_LeftKick_P2': f'{p2_sdl}/FaceSouth',
        'Tekken_RightKick_P2': f'{p2_sdl}/FaceEast',
        'SoulCal_Horizontal_P2': f'{p2_sdl}/FaceWest',
        'SoulCal_Vertical_P2': f'{p2_sdl}/FaceNorth',
        'SoulCal_Kick_P2': f'{p2_sdl}/FaceEast',
        'SoulCal_Guard_P2': f'{p2_sdl}/FaceSouth',
        'BloodyRoar_Punch_P2': f'{p2_sdl}/FaceWest',
        'BloodyRoar_Kick_P2': f'{p2_sdl}/FaceSouth',
        'BloodyRoar_Beast_P2': f'{p2_sdl}/FaceEast',
        'BloodyRoar_Block_P2': f'{p2_sdl}/FaceNorth',
        'Fate_Weak_P2': f'{p2_sdl}/FaceWest',
        'Fate_Medium_P2': f'{p2_sdl}/FaceNorth',
        'Fate_Strong_P2': f'{p2_sdl}/FaceEast',
        'Fate_Guard_P2': f'{p2_sdl}/FaceSouth',
        'Kinnikuman_Attack_P2': f'{p2_sdl}/FaceWest',
        'Kinnikuman_ThrowGrab_P2': f'{p2_sdl}/FaceNorth',
        'Kinnikuman_Special_P2': f'{p2_sdl}/FaceEast',
        'Kinnikuman_Guard_P2': f'{p2_sdl}/FaceSouth',
        'PrideGP_LeftPunch_P2': f'{p2_sdl}/FaceWest',
        'PrideGP_RightPunch_P2': f'{p2_sdl}/FaceNorth',
        'PrideGP_LeftKick_P2': f'{p2_sdl}/FaceSouth',
        'PrideGP_RightKick_P2': f'{p2_sdl}/FaceEast',
        'Basara_Weak_P2': f'{p2_sdl}/FaceWest',
        'Basara_Medium_P2': f'{p2_sdl}/FaceNorth',
        'Basara_Strong_P2': f'{p2_sdl}/FaceEast',
        'Basara_Striker_P2': f'{p2_sdl}/FaceSouth',
        'DragonBallZ_Light_P2': f'{p2_sdl}/FaceWest',
        'DragonBallZ_Heavy_P2': f'{p2_sdl}/FaceNorth',
        'DragonBallZ_Guard_P2': f'{p2_sdl}/FaceSouth',
        'DragonBallZ_Jump_P2': f'{p2_sdl}/FaceEast',
        'YuYu_Punch_P2': f'{p2_sdl}/FaceWest',
        'YuYu_Kick_P2': f'{p2_sdl}/FaceNorth',
        'YuYu_Guard_P2': f'{p2_sdl}/FaceSouth',
        'SixButton_LightPunch_P2': f'{p2_sdl}/FaceWest',
        'SixButton_MediumPunch_P2': f'{p2_sdl}/FaceNorth',
        'SixButton_HeavyPunch_P2': f'{p2_sdl}/LeftShoulder',
        'SixButton_LightKick_P2': f'{p2_sdl}/FaceSouth',
        'SixButton_MediumKick_P2': f'{p2_sdl}/FaceEast',
        'SixButton_HeavyKick_P2': f'{p2_sdl}/RightShoulder',
        'P2_DonLeft': f'{p2_sdl}/FaceWest',
        'P2_DonRight': f'{p2_sdl}/FaceNorth',
        'P2_KaLeft': f'{p2_sdl}/FaceSouth',
        'P2_KaRight': f'{p2_sdl}/FaceEast',
        'Smash_TopSpin_P2': f'{p2_sdl}/FaceSouth',
        'Smash_Slice_P2': f'{p2_sdl}/FaceWest',
        'Technic_Activate_P2': f'{p2_sdl}/FaceWest',
        'Technic_Action_P2': f'{p2_sdl}/FaceSouth',
        'Technic_Super_P2': f'{p2_sdl}/FaceEast',
        'Baseball_A_P2': f'{p2_sdl}/FaceSouth',
        'Baseball_B_P2': f'{p2_sdl}/FaceWest',
        'Baseball_C_P2': f'{p2_sdl}/FaceNorth',
        'GundamQuiz_Target_P2': f'{p2_sdl}/FaceEast',
        'GundamQuiz_Shoot_P2': f'{p2_sdl}/FaceWest',
        'GundamQuiz_Melee_P2': f'{p2_sdl}/FaceNorth',
        'GundamQuiz_Jump_P2': f'{p2_sdl}/FaceSouth',
        'Inufuku_1_P2': f'{p2_sdl}/FaceNorth',
        'Inufuku_2_P2': f'{p2_sdl}/FaceSouth',
        'Inufuku_3_P2': f'{p2_sdl}/FaceWest',
        'Inufuku_4_P2': f'{p2_sdl}/FaceEast',
        # Generic & Special buttons mapping
        'P1_Button1': f'{p1_sdl}/FaceSouth',
        'P2_Button1': f'{p2_sdl}/FaceSouth',
        'P1_Service': f'{p1_sdl}/LeftStick',
        'P2_Service': f'{p2_sdl}/LeftStick',
        'ToggleTestMode': f'{p1_sdl}/RightStick',
        'Coin1': f'{p1_sdl}/Back',
        'P1_Start': f'{p1_sdl}/Start',
        'P2_Start': f'{p2_sdl}/Start',
    }

    for k, v in jvs_mappings.items():
        pcsx2x6_ini_config.set('JVS', k, v)

    _add_binding(pcsx2x6_ini_config, 'JVS', 'Coin1', 'Keyboard/F12')

    if pad2 is not None:
        _add_binding(pcsx2x6_ini_config, 'JVS', 'Coin1', f'{p2_sdl}/Back')

    wheel_paths = set(wheels) | {path for path, device in get_device_info().items() if device.is_wheel}
    panel = next((pad for pad in controllers if pad.device_path not in wheel_paths), None)
    if panel is not None and panel is not pad1:
        _add_binding(pcsx2x6_ini_config, 'JVS', 'P1_Service', f'SDL-{panel.index}/LeftStick')
        _add_binding(pcsx2x6_ini_config, 'JVS', 'ToggleTestMode', f'SDL-{panel.index}/RightStick')

    slots = _evdev_pointer_slots() if guns else {}
    crosshair = config.get_bool('pcsx2x6_crosshairs', guns_need_crosses(guns))
    for player, gun in enumerate(guns[:2], start=1):
        if (slot := slots.get(gun.node)) is None:
            continue

        usb = f'USB{player}'
        pcsx2x6_ini_config.add_section(usb)
        pcsx2x6_ini_config.set(usb, 'guncon2_Pointer', f'Pointer-{slot}')
        pcsx2x6_ini_config.set(
            usb, 'guncon2_cursor_path', str(_PCSX2X6_RESOURCES_DIR / 'crosshairs' / 'default.png') if crosshair else ''
        )
        pcsx2x6_ini_config.set(usb, 'guncon2_cursor_color', '#0000ff' if player == 1 else '#ff0000')

        for section, key, button in (
            (usb, 'guncon2_Trigger', 'left'),
            (usb, 'guncon2_A', 'right'),
            ('JVS', f'P{player}_Start', 'middle'),
            ('JVS', 'Coin1', '1'),
            ('JVS', f'P{player}_Button1', '2'),
        ):
            if button in gun.buttons:
                _add_binding(pcsx2x6_ini_config, section, key, f'EvdevMouse-{slot}/{_EVDEV_BUTTONS[button]}')

    ## [GameList]
    if not pcsx2x6_ini_config.has_section('GameList'):
        pcsx2x6_ini_config.add_section('GameList')

    pcsx2x6_ini_config.set('GameList', 'RecursivePaths', str(ROMS / 'namco2x6'))

    with config_file_name.open('w') as configfile:
        pcsx2x6_ini_config.write(configfile)
