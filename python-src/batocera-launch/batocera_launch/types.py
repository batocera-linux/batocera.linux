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
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Self, TypedDict, cast

_logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


@dataclass(slots=True, frozen=True)
class Resolution:
    width: int
    height: int


class ScreenInfoDict(TypedDict):
    name: str
    width: int
    height: int
    x: int
    y: int


@dataclass(slots=True, frozen=True)
class ScreenInfo:
    name: str
    resolution: Resolution
    x: int
    y: int

    @classmethod
    def from_dict(cls, *infos: ScreenInfoDict) -> list[Self]:
        return [
            cls(
                name=info['name'],
                resolution=Resolution(width=info['width'], height=info['height']),
                x=info['x'],
                y=info['y'],
            )
            for info in infos
        ]


class HotkeysContext(TypedDict):
    name: str
    keys: dict[str, str | Sequence[str]]  # Sequence[str] covers both str and list[str]


@dataclass(slots=True, frozen=True)
class BezelFiles:
    png: Path
    info: Path | None = None
    layout: Path | None = None
    mame_zip: Path | None = None
    specific_to_game: bool = False


@dataclass(slots=True, frozen=True)
class BezelInfo:
    width: int | None
    height: int | None
    top: int | None
    bottom: int | None
    left: int | None
    right: int | None
    opacity: float | None
    message_x: float | None
    message_y: float | None

    @classmethod
    def load_from_json(cls, path: Path | None, /) -> Self:
        info: dict[str, Any] = {}

        if path is not None and path.exists():
            try:
                info = cast('dict[str, Any]', json.loads(path.read_text()))
            except Exception:
                _logger.warning('Unable to read %s', path)

        if 'width' in info and 'height' in info:
            _logger.info('Bezel size read from %s', path)

        return cls(
            width=info.get('width'),
            height=info.get('height'),
            top=info.get('top'),
            bottom=info.get('bottom'),
            left=info.get('left'),
            right=info.get('right'),
            opacity=info.get('opacity'),
            message_x=info.get('messagex'),
            message_y=info.get('messagey'),
        )
