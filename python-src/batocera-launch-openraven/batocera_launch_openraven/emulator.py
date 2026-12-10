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

import asyncio
import json
import logging
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final

from batocera_common.dataclasses import cached_dataclass, cached_property
from batocera_common.paths import SCREENSHOTS
from batocera_launch import BatoceraException, Command, Emulator, HotkeysContext

if TYPE_CHECKING:
    from batocera_launch.devices.controller import Controller
    from batocera_launch.devices.gun import Gun

_logger: Final = logging.getLogger(__name__)

_LIB_DIR: Final = Path('/usr/lib/openraven')
_PAD_INPUTS: Final = {
    'start': 'start',
    'select': 'y',
    'l3': 'back',
    'pagedown': 'rb',
    'l2': 'lt',
    'r2': 'rt',
    'joystick1left': 'lx',
    'joystick1up': 'ly',
    'joystick2left': 'rx',
    'joystick2up': 'ry',
}
# gun buttons: the trigger fires, right reloads, middle joins, 1 adds a coin, 2 throws a grenade
_GUN_BUTTONS: Final = {'left': 'rt', 'right': 'rb', 'middle': 'start', '1': 'y', '2': 'lt'}
# the sign ES usually stores for an axis (sticks -1 for left/up, triggers +1 when pressed); any other sign is inverted
_NATURAL_SIGN: Final = {'lt': '1', 'rt': '1'}
# browser stream sound: copy the game's sound into a pipe that rio2pad's stream server reads
_STREAM_TAP: Final = """
pcm.halo_streamtap {
    type plug
    slave { pcm "halo_streamfile" format S16_LE rate 48000 channels 2 }
}
pcm.halo_streamfile {
    type file
    slave.pcm "halo_stereo"
    file "/pm/g7/dump/stream_audio.pcm"
    format "raw"
}
"""
# ES options and the graphics.ini keys they set; the F1 menu edits the same file
_INI_OPTIONS: Final = {
    'openraven_upscaler': 'UPSCALER',
    'openraven_fsr_quality': 'FSR_QUALITY',
    'openraven_fsr_sharpness': 'FSR_SHARPNESS',
    'openraven_smaa': 'ENABLE_SMAA',
    'openraven_frame_gen': 'FRAME_GEN',
    'openraven_fg_mode': 'FG_MODE',
    'openraven_vsync': 'VSYNC',
    'openraven_fps_cap': 'FPS_CAP',
    'openraven_hor_plus': 'HOR_PLUS',
    'openraven_fov': 'FOV_SCALE',
    'openraven_show_fps': 'show_fps',
    'openraven_hdr_peak': 'HDR_PEAK',
    'openraven_hdr_paperwhite': 'HDR_PAPERWHITE',
    'openraven_hdr_highlights': 'HDR_HIGHLIGHTS',
    'openraven_volume': 'volume',
    'openraven_players': 'players',
    'openraven_wide4': 'wide4',
    'openraven_freeplay': 'free_play',
    'openraven_skip_boot': 'skip_boot',
    'openraven_aim': 'aim',
    'openraven_stick_speed': 'stick_speed',
    'openraven_mouse': 'mouse',
    'openraven_coop': 'coop',
    'openraven_coop_address': 'coop_address',
    'openraven_coop_players': 'coop_players',
    'openraven_coop_port': 'coop_port',
    'openraven_coop_delay': 'coop_delay',
    'openraven_coop_upnp': 'coop_upnp',
    'openraven_stream': 'stream',
    'openraven_stream_port': 'stream_port',
    'openraven_stream_height': 'stream_height',
    'openraven_stream_kbps': 'stream_kbps',
    'openraven_stream_encoder': 'stream_encoder',
}


def _find_halo_dir(root: Path, /) -> Path:
    for candidate in (root / 'pm' / 'g7' / 'halo', root / 'halo', root):
        if (candidate / 'data').is_dir():
            return candidate
    raise BatoceraException(f'No pm/g7/halo game folder found in {root}')


def _pad_map(pad: Controller, /) -> str:
    entries: list[str] = []
    for es_name, name in _PAD_INPUTS.items():
        input = pad.inputs.get(es_name)
        if input is None or input.code is None:
            continue
        if input.type == 'button':
            entries.append(f'{name}=K{input.code}')
        elif input.type == 'axis':
            inverted = input.value != _NATURAL_SIGN.get(name, '-1')
            entries.append(f'{name}=A{"-" if inverted else ""}{input.code}')
    return ','.join(entries)


def _gun_map(gun: Gun, /) -> str:
    entries = [f'{_GUN_BUTTONS[button]}=K{code}' for button, code in gun.button_map.items() if button in _GUN_BUTTONS]
    return ','.join([*entries, 'gx=A0', 'gy=A1'])


def _read_ini(path: Path, /) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text().splitlines():
        key, sep, value = line.partition('=')
        if sep and not key.lstrip().startswith('#'):
            values[key.strip()] = value.split('#', 1)[0].strip()
    return values


def _set_ini(path: Path, values: dict[str, str], /) -> None:
    lines = path.read_text().splitlines()
    pending = dict(values)
    for i, line in enumerate(lines):
        key, sep, _ = line.partition('=')
        if sep and not key.lstrip().startswith('#') and key.strip() in pending:
            lines[i] = f'{key.strip()} = {pending.pop(key.strip())}'
    lines.extend(f'{key} = {value}' for key, value in pending.items())
    path.write_text('\n'.join(lines) + '\n')


async def _game_stream_ids() -> set[str]:
    proc = await asyncio.create_subprocess_exec(
        'pactl', '-f', 'json', 'list', 'sink-inputs', stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL
    )
    out, _ = await proc.communicate()
    try:
        inputs = json.loads(out or b'[]')
    except ValueError:
        return set()
    return {
        str(entry['index'])
        for entry in inputs
        if entry.get('properties', {}).get('application.name') == 'PipeWire ALSA [game]'
        or entry.get('properties', {}).get('application.process.binary') == 'game'
    }


async def _set_game_volume(volume: str, /) -> None:
    # boost each new game stream once in the first minute, then leave it to the volume keys
    done: set[str] = set()
    for _ in range(30):
        await asyncio.sleep(2)
        for stream in await _game_stream_ids() - done:
            proc = await asyncio.create_subprocess_exec(
                'pactl', 'set-sink-input-volume', stream, volume, stderr=asyncio.subprocess.DEVNULL
            )
            if await proc.wait() == 0:
                done.add(stream)


def _settings_env(settings: dict[str, str], /, *, guns: bool) -> dict[str, str]:
    env = {
        'RIO2PAD_PLAYERS': settings.get('players', '2'),
        'RAVEN_WIDE4': settings.get('wide4', 'hybrid'),
        'RIO2PAD_STICKSPEED': settings.get('stick_speed', '0.25'),
        'RIO2PAD_MOUSE': '0' if guns else settings.get('mouse', 'screen'),
        'RIO2PAD_MOUSESENS': settings.get('mouse_sens', '1.0'),
        'RIO2PAD_SKIPBOOT': settings.get('skip_boot', '1'),
    }
    for player in range(1, 5):
        env[f'RIO2PAD_INVERTY_P{player}'] = settings.get(f'invert_y_p{player}', '0')
    if settings.get('aim') == 'abs':
        env['RIO2PAD_AIM'] = 'abs'
    if settings.get('free_play') == '0':
        env['RIO2PAD_FREEPLAY'] = '0'

    match settings.get('coop', 'off'):
        case 'host':
            env['RAVEN_COOP'] = 'host'
        case 'join' if address := settings.get('coop_address'):
            env['RAVEN_COOP'] = f'join:{address}'
        case 'join':
            _logger.warning('Online co-op is set to join, but no host address is set: co-op off')
        case _:
            pass
    if 'RAVEN_COOP' in env:
        env.update(
            RAVEN_COOP_PLAYERS=settings.get('coop_players', '2'),
            RAVEN_COOP_PORT=settings.get('coop_port', '27500'),
            RAVEN_COOP_DELAY=settings.get('coop_delay', '3'),
            RAVEN_COOP_UPNP=settings.get('coop_upnp', '1'),
        )

    env.update(
        RAVEN_STREAM=settings.get('stream', '0'),
        RAVEN_STREAM_PORT=settings.get('stream_port', '27600'),
        RAVEN_STREAM_HEIGHT=settings.get('stream_height', '720'),
        RAVEN_STREAM_KBPS=settings.get('stream_kbps', '8000'),
        RAVEN_STREAM_ENCODER=settings.get('stream_encoder', 'auto'),
    )
    if env['RAVEN_STREAM'] == '1':
        env['RAVEN_STREAM_AUDIO'] = '/pm/g7/dump/stream_audio.pcm'
    return env


def _write_asoundrc(path: Path, dump: Path, /, *, stream: bool) -> None:
    conf = (_LIB_DIR / 'halo_asound.conf').read_text()
    tap = dump / 'stream_audio.pcm'
    tap.unlink(missing_ok=True)
    if stream:
        # 2 players play through default and 4 players through surround51/40, so route them all through the tap
        conf = conf.replace('"halo_stereo"', '"halo_streamtap"').replace(
            'pcm { type pipewire }', 'pcm "halo_streamtap"', 1
        )
        conf += _STREAM_TAP
        os.mkfifo(tap)
    path.write_text(conf)


@dataclass(slots=True)
class _OpenRavenCommand(Command):
    ini: Path = field(default_factory=Path)
    save_dir: Path = field(default_factory=Path)
    guns: bool = False

    async def run(self) -> int:
        base_env = dict(self.env)
        restart_flag = self.save_dir / 'dump' / 'restart'
        while True:
            # the F1 menu's Restart sets this flag: start the game again with the settings it saved
            restart_flag.unlink(missing_ok=True)
            settings = _read_ini(self.ini)
            env = _settings_env(settings, guns=self.guns)
            _write_asoundrc(self.save_dir / 'asoundrc', self.save_dir / 'dump', stream=env['RAVEN_STREAM'] == '1')
            self.env = base_env | env
            volume = asyncio.create_task(_set_game_volume(settings.get('volume', '100%')))
            try:
                exit_code = await super().run()
            finally:
                volume.cancel()
            if not restart_flag.exists():
                # bwrap returns 255 when the game is ended by a signal, as the exit hotkey does
                return 0 if exit_code == 255 else exit_code


@cached_dataclass
class OpenRaven(Emulator):
    @cached_property
    def hotkeygen_context(self) -> HotkeysContext:
        return {
            'name': 'openraven',
            # the game ignores requests to close its window, but stops on SIGTERM
            'keys': {'exit': "pkill -f '^[.]/game -f'"},
        }

    @cached_property
    def in_game_ratio(self) -> float:
        return 16 / 9

    @cached_property
    def _hdr(self) -> bool:
        if not self.config.get_bool('openraven_hdr'):
            return False
        if not self.config.get_bool('display.hdr'):
            _logger.warning('HDR needs an HDR screen with HDR on in System Settings > Hardware, running in SDR')
            return False
        return True

    def _graphics_ini(self) -> Path:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        ini = self.config_dir / 'graphics.ini'
        if not ini.exists():
            ini.write_text((_LIB_DIR / 'graphics.default.ini').read_text())
            preset = self.config.get_str('openraven_preset', 'medium')
        else:
            preset = self.config.get_str('openraven_preset')

        values: dict[str, str] = {}
        if preset:
            values.update(_read_ini(_LIB_DIR / 'presets' / f'{preset}.ini'), preset=preset)
        values.update(
            resolution=f'{self.resolution.width}x{self.resolution.height}',
            autodetect='0',
            HDR='1' if self._hdr else '0',
        )
        for option, key in _INI_OPTIONS.items():
            if value := self.config.get_str(option):
                values[key] = value
        if invert_y := self.config.get_str('openraven_invert_y'):
            values.update({f'invert_y_p{player}': invert_y for player in range(1, 5)})
        _set_ini(ini, values)
        return ini

    async def configure(self) -> Command:
        root = self.rom if self.rom.is_dir() else self.rom.parent
        halo_dir = _find_halo_dir(root)
        game = halo_dir / 'game'
        if not (game.exists() and (halo_dir / 'halo.so').exists()):
            raise BatoceraException(f'The unencrypted v3.11 game and halo.so are missing from {halo_dir}')

        ini = self._graphics_ini()

        save_dir = self.saves_dir / self.config.rom.stem
        upper, work, dump = save_dir / 'upper', save_dir / 'work', save_dir / 'dump'
        dump_work, home = save_dir / 'dump-work', save_dir / 'home'
        for directory in (upper / 'pmuser' / 'messages', work, dump, dump_work, home, SCREENSHOTS):
            directory.mkdir(parents=True, exist_ok=True)
        # dumps packed on Windows lose the executable bit, so put an executable copy in the overlay
        if not os.access(game, os.X_OK) and not (upper / 'game').exists():
            shutil.copyfile(game, upper / 'game')
            (upper / 'game').chmod(0o755)
        # halo.so reads its dongle files from the game's own pm/g7/dump
        game_dump = halo_dir.parent / 'dump'
        if game_dump.is_dir():
            dump_mount = ['--overlay-src', game_dump, '--overlay', dump, dump_work, '/pm/g7/dump']
        else:
            dump_mount = ['--bind', dump, '/pm/g7/dump']

        environment: dict[str, str | Path] = {}
        guns = self.guns[:4] if self.config.use_guns else ()
        devices = [(gun.node, _gun_map(gun)) for gun in guns]
        devices += [(pad.device_path, _pad_map(pad)) for pad in self.controllers]
        for player, (node, mapping) in enumerate(devices[:4], start=1):
            environment[f'RIO2PAD_EVDEV{player}'] = node
            environment[f'RIO2PAD_EVMAP{player}'] = mapping

        sandbox: list[str | Path] = ['bwrap', '--die-with-parent', '--tmpfs', '/']
        for entry in sorted(Path('/').iterdir()):
            if entry.name in ('proc', 'dev') or entry.name.startswith('.'):
                continue
            if entry.is_symlink():
                sandbox += ['--symlink', entry.readlink(), entry]
            elif entry.is_dir():
                sandbox += ['--bind', entry, entry]
        sandbox += [
            '--proc', '/proc',
            '--dev-bind', '/dev', '/dev',
            '--tmpfs', '/pm',
            '--overlay-src', halo_dir,
            '--overlay', upper, work, '/pm/g7/halo',
            '--ro-bind-try', halo_dir / 'eFileMaps', '/eFileMaps',
            *dump_mount,
            '--bind', ini, '/pm/g7/graphics.ini',
            # use home to keep Mesa's shader cache between launches
            '--bind', home, '/pm/g7/home',
            '--ro-bind', save_dir / 'asoundrc', '/pm/g7/home/.asoundrc',
            '--setenv', 'HOME', '/pm/g7/home',
            '--setenv', 'RAVENGFX_CONF', '/pm/g7/graphics.ini',
            '--setenv', 'RAVEN_PRESET_DIR', _LIB_DIR / 'presets',
            '--setenv', 'RAVEN_SHOTDIR', SCREENSHOTS,
            '--setenv', 'RAVEN_RESTART_FLAG', '/pm/g7/dump/restart',
            '--setenv', 'LD_BIND_NOW', '1',
            '--setenv', 'LD_LIBRARY_PATH', f'{_LIB_DIR / "lib"}:/usr/lib:/lib',
            '--setenv', 'LD_PRELOAD', f'/pm/g7/halo/halo.so {_LIB_DIR / "rio2pad.so"} {_LIB_DIR / "ravengfx.so"}',
            '--chdir', '/pm/g7/halo',
            './game', f'-f{self.resolution.width}x{self.resolution.height}', '-n',
        ]  # fmt: skip

        command = _OpenRavenCommand(sandbox, env=environment, ini=ini, save_dir=save_dir, guns=bool(guns))
        if self._hdr and self.uses_gamescope:
            # gamescope's WSI layer lets the game's Vulkan output use HDR10
            command.update_env(ENABLE_GAMESCOPE_WSI='1')
        return command
