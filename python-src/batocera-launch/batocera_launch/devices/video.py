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
import logging
import os
import re
import subprocess
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, Literal

from batocera_common.asyncio import run

from ..types import Resolution, ScreenInfo

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Sequence

    from ..config.config import SystemConfig

_logger: Final = logging.getLogger(__name__)
_ROTATION_FILE: Final = Path('/var/run/rk-rotation')
_GLXINFO_BIN: Final = Path('/usr/bin/glxinfo')


async def get_current_mode() -> str:  # noqa: RET503
    proc = await run('batocera-resolution', 'currentMode', shell=True)

    for val in proc.stdout.decode().splitlines():
        return val  # return the first line

    if TYPE_CHECKING:
        raise AssertionError('unreachable')


async def get_refresh_rate() -> str:  # noqa: RET503
    proc = await run('batocera-resolution', 'refreshRate', shell=True)

    for val in proc.stdout.decode().splitlines():
        return val  # return the first line

    if TYPE_CHECKING:
        raise AssertionError('unreachable')


async def min_to_max_resolution() -> None:
    await run('batocera-resolution', 'minTomaxResolution', shell=True)


async def change_mode(video_mode: str) -> None:
    # the backend validates the mode and reports a bad one on stderr; the game still launches
    cmd = ['batocera-resolution', 'setMode', video_mode]
    _logger.debug('change_mode(%s): %s', video_mode, cmd)
    proc = await run(*cmd, text=True)
    if proc.returncode:
        _logger.error('Error setting video mode %s: %s', video_mode, proc.stderr.strip())
    elif proc.stdout:
        _logger.debug(proc.stdout.strip())


async def get_current_resolution(name: str | None = None) -> Resolution:
    if name is None:
        proc = await run('batocera-resolution', 'currentResolution', shell=True, text=True)
    else:
        proc = await run('batocera-resolution', f'--screen {name}', 'currentResolution', shell=True, text=True)

    vals = proc.stdout.split('x')
    return Resolution(width=int(vals[0]), height=int(vals[1]))


def is_resolution_reversed() -> bool:
    return _ROTATION_FILE.exists()


async def list_outputs(*, timeout: float | None = None) -> list[str]:
    try:
        coro = run('batocera-resolution', 'listOutputs', shell=True, text=True, check=True)

        if timeout is not None:
            coro = asyncio.wait_for(coro, timeout=timeout)

        proc = await coro
    except Exception:
        _logger.exception('Failed to check display count')
        return []

    return proc.stdout.split()


async def get_current_output() -> str:
    proc = await run('batocera-resolution', 'currentOutput', shell=True, text=True)
    return proc.stdout.strip()


_WAYLAND_OUTPUT_NAME_RE: Final = re.compile(r'^\s+name: (?P<name>\S+)$')


def parse_wayland_outputs(info: str, /) -> list[str]:
    return [match['name'] for line in info.splitlines() if (match := _WAYLAND_OUTPUT_NAME_RE.match(line))]


async def list_wayland_outputs() -> list[str]:
    # wl_output globals in registry order, which is how Qt numbers its screens; wlr-randr orders them differently
    try:
        proc = await run('wayland-info', '-i', 'wl_output', text=True, check=True)
    except Exception as e:
        _logger.debug('Failed to list wayland outputs: %s', e)
        return []

    return parse_wayland_outputs(proc.stdout)


async def supports_system_rotation() -> bool:
    proc = await run('batocera-resolution', 'supportSystemRotation', shell=True, text=True)
    return proc.returncode == 0


async def get_screens(config: SystemConfig, /) -> list[ScreenInfo]:
    outputs = await list_outputs()
    infos: list[ScreenInfo] = []

    # output 1
    output_1 = await get_current_output()
    resolution_1 = await get_current_resolution()
    infos.append(ScreenInfo(output_1, resolution_1, 0, 0))

    # output 2
    output_2: str | None = None

    # find the configured one
    if (
        (output_2_config := config.get_str('videooutput2'))
        and output_2_config in outputs
        and output_2_config != output_1
    ):
        output_2 = output_2_config

    # find the first one
    if output_2 is None:
        for output in outputs:
            if output != output_1:
                output_2 = output
                break

    resolution_2: Resolution | None = None
    if output_2 is not None:
        try:
            resolution_2 = await get_current_resolution(output_2)
            infos.append(ScreenInfo(output_2, resolution_2, resolution_1.width, 0))
        except Exception:
            pass  # ignore bad information

    # output 3
    output_3 = None

    # find the configured one
    if (
        (output_3_config := config.get('videooutput3'))
        and output_3_config in outputs
        and output_3_config not in (output_1, output_2)
    ):
        output_3 = output_3_config

    # find the first one
    if output_3 is None:
        for output in outputs:
            if output not in (output_1, output_2):
                output_3 = output
                break

    if output_3 is not None:
        try:
            resolution_3 = await get_current_resolution(output_3)
            infos.append(
                ScreenInfo(
                    output_3,
                    resolution_3,
                    # if resolution_2 can't be determined, place screen 3 where screen 2 would be
                    resolution_1.width + (0 if resolution_2 is None else resolution_2.width),
                    0,
                )
            )
        except Exception:
            pass  # ignore bad information

    _logger.debug('Screens: %s', infos)

    return infos


def find_screen(
    screens: Sequence[ScreenInfo], output: Literal['primary', 'secondary', 'tertiary'], /
) -> ScreenInfo | None:
    if output == 'tertiary':
        return screens[2] if len(screens) > 2 else None

    if output == 'secondary':
        return screens[1] if len(screens) > 1 else None

    return screens[0]


async def configure_windows(
    rule_set: str, primary: ScreenInfo | None, secondary: ScreenInfo | None, tertiary: ScreenInfo | None = None, /
) -> None:
    try:
        await run(
            'batocera-resolution',
            'configureWindow',
            '--primary',
            '' if primary is None else primary.name,
            '--secondary',
            '' if secondary is None else secondary.name,
            '--tertiary',
            '' if tertiary is None else tertiary.name,
            rule_set,
            check=True,
        )
    except Exception:
        _logger.exception('Failed to configure windows')


@dataclass(slots=True, frozen=True)
class GLInfo:
    vendor: str
    version: float


_OPENGL_VENDOR_RE: Final = re.compile(r'^OpenGL vendor string: (?P<vendor>.*)$')
_OPENGL_VERSION_RE: Final = re.compile(r'^OpenGL version string: (?P<version>\d+\.\d+)\b')


_PCI_GPU_VENDORS: Final = {'0x10de': 'nvidia', '0x1002': 'amd', '0x8086': 'intel'}


def _pci_gpu_vendor() -> str:
    for path in sorted(Path('/sys/class/drm').glob('card[0-9]*/device/vendor')):
        try:
            vendor = path.read_text().strip()
        except OSError:
            continue

        if vendor in _PCI_GPU_VENDORS:
            return _PCI_GPU_VENDORS[vendor]

    return 'unknown'


def gl_info() -> GLInfo:
    vendor = _pci_gpu_vendor()
    version = 0

    # glxinfo needs an X client, which on wayland means spawning Xwayland: only worth it where the version matters
    if _GLXINFO_BIN.exists() and (not os.environ.get('WAYLAND_DISPLAY') or vendor in ('nvidia', 'amd')):
        try:
            output = subprocess.run(['glxinfo', '-B'], capture_output=True, text=True, check=True).stdout

            for line in output.splitlines():
                if match := _OPENGL_VENDOR_RE.match(line):
                    gl_vendor = match.group('vendor').strip().casefold()
                    # 'NVIDIA Corporation', 'AMD', 'Intel': keep the short names callers compare against
                    vendor = next((name for name in _PCI_GPU_VENDORS.values() if name in gl_vendor), gl_vendor)
                if match := _OPENGL_VERSION_RE.match(line):
                    version = float(match.group('version').strip())
        except Exception:
            pass

    return GLInfo(vendor=vendor, version=version)


async def get_gl_info() -> GLInfo:
    return await asyncio.to_thread(gl_info)


@asynccontextmanager
async def prepare_resolution(limit_resolution: bool, target_mode: str, /) -> AsyncGenerator[Resolution]:
    original_mode = await get_current_mode()
    current_mode = original_mode

    restore_resolution = False
    game_resolution: Resolution | None = None

    if limit_resolution:
        # Limit the display resolution to the maximum supported resolution before starting the game
        _logger.debug('min_to_max_resolution')
        _logger.debug('video mode before minmax: %s', original_mode)

        await min_to_max_resolution()

        # no mode change follows, so both can be queried at once
        if target_mode == 'default':
            current_mode, game_resolution = await asyncio.gather(get_current_mode(), get_current_resolution())
        else:
            current_mode = await get_current_mode()

        if current_mode != original_mode:
            restore_resolution = True

    _logger.debug('current video mode: %s', current_mode)
    _logger.debug('target video mode: %s', target_mode)

    if target_mode != 'default' and target_mode != current_mode:
        await change_mode(target_mode)
        restore_resolution = True

    if game_resolution is None:
        game_resolution = await get_current_resolution()

    if is_resolution_reversed():
        game_resolution = Resolution(width=game_resolution.height, height=game_resolution.width)

    _logger.debug('resolution: %sx%s', game_resolution.width, game_resolution.height)

    try:
        yield game_resolution
    finally:
        if restore_resolution:
            try:
                await change_mode(original_mode)
            except Exception:
                pass
