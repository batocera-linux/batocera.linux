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

from typing import TYPE_CHECKING

import pytest

from batocera_launch.devices.controller import Controller

if TYPE_CHECKING:
    from evdev import ecodes
    from pytest_mock import MockerFixture
else:
    ecodes = pytest.importorskip('evdev').ecodes

_PAD = '/dev/input/event3'
_SENSOR = '/dev/input/event4'


def _controller() -> Controller:
    return Controller(
        name='Test Pad',
        type='joystick',
        guid='050000005e0400008e02000030110000',
        player_number=1,
        index=0,
        real_name='Test Pad',
        device_path=_PAD,
        button_count=11,
        hat_count=1,
        axis_count=7,
    )


def _mock_devices(mocker: MockerFixture, devices: dict[str, tuple[str, list[int]]], /) -> None:
    def open_device(path: str) -> object:
        if path not in devices:
            raise OSError
        uniq, props = devices[path]
        device = mocker.MagicMock(uniq=uniq)
        device.input_props.return_value = props
        return device

    mocker.patch('evdev.list_devices', return_value=[_PAD, _SENSOR])
    mocker.patch('evdev.InputDevice', side_effect=open_device)


@pytest.mark.parametrize(
    ('pad_uniq', 'sensor_uniq', 'props', 'expected'),
    [
        ('aa:bb', 'aa:bb', [ecodes.INPUT_PROP_ACCELEROMETER], True),
        ('aa:bb', 'cc:dd', [ecodes.INPUT_PROP_ACCELEROMETER], False),
        ('aa:bb', 'aa:bb', [ecodes.INPUT_PROP_POINTER], False),
        ('', '', [ecodes.INPUT_PROP_ACCELEROMETER], False),
    ],
)
def test_sensor_belongs_to_the_pad_with_its_uniq(
    mocker: MockerFixture, pad_uniq: str, sensor_uniq: str, props: list[int], expected: bool
) -> None:
    _mock_devices(mocker, {_PAD: (pad_uniq, []), _SENSOR: (sensor_uniq, props)})

    assert _controller().has_motion_sensor() is expected


def test_devices_that_are_gone_are_skipped(mocker: MockerFixture) -> None:
    _mock_devices(mocker, {_PAD: ('aa:bb', [])})

    assert _controller().has_motion_sensor() is False
