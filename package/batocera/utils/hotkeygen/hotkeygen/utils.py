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
import os
import re
from typing import TYPE_CHECKING

from batocera_common.paths import existing_files_in_directories

from .paths import (
    CONFIG_DEFAULTDIR,
    CONFIG_SYSTEMDIR,
    CONFIG_USERDIR,
    DEVICE_NAME,
    ES_INPUT_FILES,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    import evdev
    import pyudev

    from ._types import HotkeysContext, HotkeysContextMapping, KeysDict, KeysMapping


def get_input_device(udev_device: pyudev.Device, /) -> evdev.InputDevice[str] | None:
    """Get the input device path for a given udev device."""
    if udev_device.device_node is not None and udev_device.device_node.startswith('/dev/input/event'):
        import evdev

        input_device = evdev.InputDevice(udev_device.device_node)
        returned = False

        try:
            if input_device.name != DEVICE_NAME:
                capabilities = input_device.capabilities()

                if evdev.ecodes.EV_KEY in capabilities:
                    returned = True
                    return input_device
        finally:
            if not returned:
                input_device.close()

    return None


def _guid_ids(guid: str, /) -> str:
    # bus, vendor and product of an SDL GUID, the name CRC and driver bytes vary between SDL versions
    return guid[0:4] + guid[8:12] + guid[16:20]


def _device_guid_ids(device: evdev.InputDevice[str], /) -> str:
    return ''.join(
        f'{value & 0xFF:02x}{value >> 8:02x}'
        for value in (device.info.bustype, device.info.vendor, device.info.product)
    )


# parsed per file, until its mtime changes
_es_hotkey_cache: dict[Path, tuple[int, list[tuple[str, str, int]]]] = {}


def _es_file_hotkey_codes(path: Path, /) -> list[tuple[str, str, int]]:
    import xml.etree.ElementTree as ET

    try:
        mtime = path.stat().st_mtime_ns
    except OSError:
        return []

    if (cached := _es_hotkey_cache.get(path)) is not None and cached[0] == mtime:
        return cached[1]

    try:
        root = ET.parse(path).getroot()
    except OSError, ET.ParseError:
        return []

    codes: list[tuple[str, str, int]] = []

    for config in root.iterfind('./inputConfig[@type="joystick"]'):
        hotkey = config.find('./input[@name="hotkey"][@type="button"]')

        if hotkey is not None and (code := hotkey.get('code')) is not None:
            codes.append((_guid_ids(config.get('deviceGUID', '')), config.get('deviceName', ''), int(code)))

    _es_hotkey_cache[path] = (mtime, codes)
    return codes


def _es_hotkey_codes() -> list[tuple[str, str, int]]:
    return [code for path in ES_INPUT_FILES for code in _es_file_hotkey_codes(path)]


def is_hotkey_held(udev_context: pyudev.Context, /) -> bool:
    """Whether a joystick holds the button ES has configured as its hotkey."""
    held: list[tuple[str, str, set[int]]] = []

    for udev_device in udev_context.list_devices(subsystem='input', ID_INPUT_JOYSTICK='1'):
        if (input_device := get_input_device(udev_device)) is None:
            continue

        try:
            if active_keys := set(input_device.active_keys()):
                held.append((_device_guid_ids(input_device), input_device.name, active_keys))
        finally:
            input_device.close()

    if not held:
        return False

    codes = _es_hotkey_codes()

    for ids, name, active_keys in held:
        # same precedence as the launcher: GUID and name, then GUID, then name
        matches = (
            [code for c_ids, c_name, code in codes if c_ids == ids and c_name == name]
            or [code for c_ids, _, code in codes if c_ids == ids]
            or [code for _, c_name, code in codes if c_name == name]
        )

        if matches and matches[0] in active_keys:
            return True

    return False


def get_device_config_filename(device: evdev.InputDevice[str]) -> str:
    name = re.sub(r'[^a-zA-Z0-9_]', '', device.name.replace(' ', '_'))
    return f'{name}-{device.info.vendor:02x}-{device.info.product:02x}.mapping'


def get_device_mapping_path(device: evdev.InputDevice[str] | None, debug: bool) -> Path | None:
    if device is not None:
        filename = get_device_config_filename(device)

        if debug:
            print(f'...looking for {filename} in {CONFIG_USERDIR}, {CONFIG_SYSTEMDIR}')

        for path in existing_files_in_directories(filename, (CONFIG_USERDIR, CONFIG_SYSTEMDIR)):
            return path

    return None


def _load_mapping(data: dict[str, str]) -> dict[int, str]:
    try:
        from evdev import ecodes

        mapping: dict[int, str] = {}
        for key, action in data.items():
            if key in ecodes.ecodes:
                mapping[ecodes.ecodes[key]] = action
            else:
                raise Exception(f'invalid key {key!r}')
        return mapping
    except Exception as e:
        print(f'fail to load mapping : {e}')
        return {}


def get_device_mapping(device: evdev.InputDevice[str] | None, debug: bool) -> dict[int, str]:
    mapping_path = get_device_mapping_path(device, debug)

    if mapping_path is not None:
        if debug:
            print(f'using mapping {mapping_path}')

        return _load_mapping(json.loads(mapping_path.read_text()))

    data: dict[str, str] = {}

    for mapping_file in existing_files_in_directories('default_mapping.conf', (CONFIG_DEFAULTDIR, CONFIG_USERDIR)):
        if debug:
            print(f'use mapping file {mapping_file}')

        data |= json.loads(mapping_file.read_text())

    return _load_mapping(data)


async def reset_pointer_position(target_device: evdev.UInput, /) -> None:
    from evdev import ecodes

    target_device.write(ecodes.EV_REL, ecodes.REL_X, -10000)
    target_device.write(ecodes.EV_REL, ecodes.REL_Y, -10000)
    target_device.syn()

    await asyncio.sleep(0.10)

    # Only send mouse click on Wayland (unsafe on X11)
    if os.environ.get('WAYLAND_DISPLAY'):
        target_device.write(ecodes.EV_KEY, ecodes.BTN_LEFT, 1)
        target_device.syn()
        target_device.write(ecodes.EV_KEY, ecodes.BTN_LEFT, 0)
        target_device.syn()

        await asyncio.sleep(0.10)


def get_common_context_keys() -> KeysDict:
    keys: KeysDict = {}

    for common_file in existing_files_in_directories('common_context.conf', (CONFIG_DEFAULTDIR, CONFIG_USERDIR)):
        keys |= get_keys_dict(json.loads(common_file.read_text()))

    return keys


def get_ecode_name(code: int, /) -> str:
    from evdev import ecodes

    value = ecodes.keys[code]  # ecodes.keys is a combination of all KEY_ and BTN_ codes

    if isinstance(value, str):
        return value

    return value[-1]


def print_context(context: HotkeysContext) -> None:
    print(f'Context [{context["name"]}]:')

    for action, keys in context['keys'].items():
        if isinstance(keys, list):
            print(f'  {action:-<20}-> {[get_ecode_name(key) for key in keys]}')
        elif isinstance(keys, str):
            print(f'  {action:-<20}-> command [{keys}]')
        else:
            print(f'  {action:-<20}-> {get_ecode_name(keys)}')


def print_mapping(
    mapping: Mapping[int, str], associations: Mapping[int, str], /, context: HotkeysContext | None = None
) -> None:
    for k in mapping:
        k_name = get_ecode_name(k)

        if k in associations:
            if context is None:
                print(f'  {k_name:-<15}-> {associations[k]}')
            else:
                if associations[k] in context['keys']:
                    key_codes = context['keys'][associations[k]]
                    if isinstance(key_codes, list):
                        key_names = [get_ecode_name(x) for x in key_codes]
                        print(f'  {k_name:-<15}-> {associations[k]:-<15}-> {key_names}')
                    elif isinstance(key_codes, str):
                        print(f'  {k_name:-<15}-> {associations[k]:-<15}-> {key_codes}')
                    else:
                        print(f'  {k_name:-<15}-> {associations[k]:-<15}-> {get_ecode_name(key_codes)}')
                else:
                    print(f'  {k_name:-<15}-> {associations[k]:15}')


def get_keys_dict(keys: KeysMapping) -> KeysDict:
    from evdev import ecodes

    res: KeysDict = {}

    for action, key_code_names in keys.items():
        if isinstance(key_code_names, str):
            # string are key if starting by KEY_ else commands (maybe not the best choice, but simple)
            if key_code_names.startswith('KEY_'):
                if key_code_names in ecodes.ecodes:
                    res[action] = ecodes.ecodes[key_code_names]
                else:
                    raise Exception(f'invalid key {key_code_names!r}')
            else:
                # command
                res[action] = key_code_names
        else:
            codes: list[int] = []
            res[action] = codes
            for x in key_code_names:
                if x in ecodes.ecodes:
                    codes.append(ecodes.ecodes[x])
                else:
                    raise Exception(f'invalid key {x!r}')

    return res


def get_hotkeys_context(
    data: HotkeysContextMapping, /, include_common: bool = True, *, debug: bool = False
) -> HotkeysContext:
    if 'name' not in data:
        raise Exception('no name section found')
    if 'keys' not in data:
        raise Exception('no keys section found')

    context: HotkeysContext = {'name': data['name'], 'keys': get_keys_dict(data['keys'])}

    if debug:
        print_context(context)

    if include_common:
        context['keys'] |= get_common_context_keys()

    return context
