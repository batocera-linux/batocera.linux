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
from typing import TYPE_CHECKING

import pytest

from batocera_launch.devices.controller import Controller
from batocera_launch.devices.evmapy import EvmapyManager

if TYPE_CHECKING:
    from pathlib import Path
    from unittest.mock import AsyncMock

    from pytest_mock import MockerFixture


def _controller(player_number: int, device_path: str, /) -> Controller:
    return Controller(
        name='Test Pad',
        type='joystick',
        guid='030000004c050000cc09000011810000',
        player_number=player_number,
        index=player_number - 1,
        real_name='Test Pad',
        device_path=device_path,
        button_count=13,
        hat_count=1,
        axis_count=6,
    )


@pytest.fixture
def run(mocker: MockerFixture, tmp_path: Path) -> AsyncMock:
    keys_file = tmp_path / 'hotkeys.keys'
    keys_file.write_text(json.dumps({'actions_player1': [], 'actions_player2': []}))
    mocker.patch.object(EvmapyManager, '_EvmapyManager__build_merged_keys_file', return_value=keys_file)
    mocker.patch('batocera_launch.devices.evmapy.asyncio.sleep')
    return mocker.patch('batocera_launch.devices.evmapy.run')


def _manager(mocker: MockerFixture, /) -> EvmapyManager:
    emulator = mocker.MagicMock()
    emulator.controllers = [_controller(1, '/dev/input/event1'), _controller(2, '/dev/input/event2')]
    emulator.guns = []
    return EvmapyManager(emulator)


async def test_a_pad_gone_during_reconfigure_frees_its_slot(mocker: MockerFixture, run: AsyncMock) -> None:
    manager = _manager(mocker)

    def write(controller: Controller, *_: object) -> None:
        if controller.player_number == 1:
            raise FileNotFoundError(controller.device_path)

    mocker.patch.object(EvmapyManager, '_EvmapyManager__write_controller_config', side_effect=write)

    await manager._EvmapyManager__reconfigure()  # pyright: ignore

    assert [c.device_path if c else None for c in manager.controllers] == [None, '/dev/input/event2']
    assert run.await_args_list[-1].args == ('batocera-evmapy', 'start')


async def test_evmapy_is_started_again_when_reconfigure_fails(mocker: MockerFixture, run: AsyncMock) -> None:
    manager = _manager(mocker)
    mocker.patch.object(EvmapyManager, '_EvmapyManager__write_controller_config', side_effect=ValueError('bad keys'))

    with pytest.raises(ValueError, match='bad keys'):
        await manager._EvmapyManager__reconfigure()  # pyright: ignore

    assert run.await_args_list[-1].args == ('batocera-evmapy', 'start')
