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
import xml.etree.ElementTree as ET
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from pathlib import Path

    from ..rom import ShortGameID


_logger = logging.getLogger(__name__)

# hardcoded list of system for arcade
# this list can be found in es_system.yml
# at this stage we don't know if arcade will be kept as one system only in metadata, so i hardcode this list for now
_ARCADE_SYSTEMS: Final = {
    'lindbergh',
    'naomi',
    'naomi2',
    'atomiswave',
    'fbneo',
    'mame',
    'neogeo',
    'triforce',
    'hypseus-singe',
    'model1',
    'model2',
    'model3',
    'hikaru',
    'gaelco',
    'cave3rd',
    'namco2x6',
    'namco22',
    'chihiro',
    'rawthrills',
    'zn1',
    'zn2',
    'namco11',
    'namco12',
    'taitofx1',
    'taitognet',
    'tecmotps',
    'konamigv',
    'konamigq',
    'namco10',
    'konami573',
    'konamitwinkle',
}


def _update_metadata_from_element(md: dict[str, str], element: ET.Element, /, extra_log_text: str = '') -> None:
    for child in element:
        for attrib_name, attrib_value in child.attrib.items():
            key = f'{child.tag}_{attrib_name}'
            md[key] = attrib_value
            _logger.info('found game metadata %s=%s%s', key, attrib_value, extra_log_text)


def get_games_meta_data(db_xml: str | Path, system: str, game_id: ShortGameID, /) -> dict[str, str]:
    # load the database
    tree = ET.parse(db_xml)
    root: ET.Element = tree.getroot()
    md: dict[str, str] = {}

    _logger.info('looking for game metadata (%s, %s) in %s', system, game_id, db_xml)

    target_systems = {'arcade', system} if system in _ARCADE_SYSTEMS else {system}

    for system_element in root.iterfind('./system[@id]'):
        if not target_systems.intersection(system_element.attrib['id'].split(',')):
            continue

        # search the game named default
        if (default_element := system_element.find('./game[@id="default"]')) is not None:
            _update_metadata_from_element(md, default_element, extra_log_text=' (system level)')

        for game_element in system_element.iterfind('./game[@id!="default"]'):
            if game_element.attrib['id'] not in game_id:
                continue
            _update_metadata_from_element(md, game_element)
            return md

    return md
