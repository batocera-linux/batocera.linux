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

if TYPE_CHECKING:
    from pathlib import Path

    from batocera_launch import SystemConfig


def get_coin_limit(config: SystemConfig, /) -> int:
    """Return the coinlimit option: the coins per coin slot, 0 when there is no limit."""
    return max(0, round(config.get_float('coinlimit', 0)))


def set_up_coin_limit(config: SystemConfig, homepath: Path, /) -> bool:
    """Write the settings of the coinlimit plugin, if the coinlimit option is set.

    Returns whether to load the plugin.
    """
    coin_limit = get_coin_limit(config)
    if coin_limit <= 0:
        return False

    limit_dir = homepath / 'coinlimit'
    limit_dir.mkdir(parents=True, exist_ok=True)
    (limit_dir / 'plugin.cfg').write_text(json.dumps({'limit': coin_limit}))
    return True
