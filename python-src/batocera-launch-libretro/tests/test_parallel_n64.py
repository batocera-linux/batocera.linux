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
from batocera_launch_libretro.cores.parallel_n64 import ParallelN64

if TYPE_CHECKING:
    from pytest_mock import MockerFixture


@pytest.mark.parametrize(
    ('settings', 'backend', 'forced'),
    [
        ({}, 'gl', 'glcore'),
        ({'parallel-n64-gfxplugin': 'gliden64'}, 'gl', 'glcore'),
        ({'parallel-n64-gfxplugin': 'glide64'}, 'gl', None),
        ({}, 'glcore', None),
        ({'gfxbackend': 'vulkan'}, 'vulkan', 'vulkan'),
        ({'parallel-n64-gfxplugin': 'parallel'}, 'gl', 'vulkan'),
    ],
)
def test_parallel_n64_forced_backend(
    mocker: MockerFixture, settings: dict[str, str], backend: str, forced: str | None
) -> None:
    core = ParallelN64(mocker.Mock(spec=Libretro, config=Config(settings)))

    assert core.force_gfx_backend(backend) == forced
