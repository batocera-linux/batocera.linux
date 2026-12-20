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

from argparse import ArgumentParser
from pathlib import Path
from typing import TYPE_CHECKING, NotRequired, TypedDict

from batocera_common.yaml import safe_dump_yaml12, safe_load_yaml12

if TYPE_CHECKING:
    from .types import LabWCRule


class LabWCEmulatorInfo(TypedDict):
    window_rules: NotRequired[list[LabWCRule]]


class EmulatorInfo(TypedDict):
    labwc: NotRequired[LabWCEmulatorInfo]


def _rule_set_name(info_file: Path, /) -> str | None:
    match info_file.stem.split('.'):
        case [emulator, 'emulator']:
            return emulator
        case [core, emulator, 'core']:
            return f'{emulator}.{core}'
        case _:
            return None


def _main(info_path_file: Path, destination_dir: Path, /) -> None:
    for info_file, rule_set in (
        (info_file, rule_set)
        for str_path in info_path_file.read_text().strip().split()
        if (info_file := Path(str_path))
        and info_file.suffix in ('.yml', '.yaml')
        and (rule_set := _rule_set_name(info_file)) is not None
    ):
        emulator_info = safe_load_yaml12(info_file, EmulatorInfo) or {}

        if 'labwc' in emulator_info and 'window_rules' in emulator_info['labwc']:
            safe_dump_yaml12(
                emulator_info['labwc']['window_rules'],
                destination_dir / f'{rule_set}.labwc-rules.yml',
            )


def main() -> None:
    parser = ArgumentParser()
    parser.add_argument(
        'info_path_file',
        type=Path,
        help='Path to file containing paths of YAML files to build labwc rule sets from',
    )
    parser.add_argument(
        'destination_dir',
        type=Path,
        help='Path to directory where the built rule sets will be written',
    )

    args = parser.parse_args()

    _main(args.info_path_file, args.destination_dir)


if __name__ == '__main__':
    main()
