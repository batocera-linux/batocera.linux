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

from batocera_launch.config.config import Config
from batocera_launch_libretro import Libretro
from batocera_launch_libretro.cores.mupen64plus_next import Mupen64PlusNext

if TYPE_CHECKING:
    from pytest_mock import MockerFixture


@pytest.mark.parametrize(
    ('settings', 'backend', 'forced'),
    [
        ({}, 'glcore', None),
        ({'mupen64plus-rdpPlugin': 'gliden64'}, 'glcore', None),
        ({'mupen64plus-rdpPlugin': 'parallel'}, 'glcore', 'vulkan'),
        ({'mupen64plus-rdpPlugin': 'parallel'}, 'gl', 'vulkan'),
    ],
)
def test_mupen64plus_next_parallel_forces_vulkan(
    mocker: MockerFixture, settings: dict[str, str], backend: str, forced: str | None
) -> None:
    core = Mupen64PlusNext(mocker.Mock(spec=Libretro, config=Config(settings)))

    assert core.force_gfx_backend(backend) == forced
