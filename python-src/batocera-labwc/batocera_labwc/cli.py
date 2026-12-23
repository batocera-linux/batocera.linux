#!/usr/bin/env python3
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

import argparse
from pathlib import Path

from batocera_common.paths import BATOCERA_SHARE_DIR

from .config import RC_XML, LabWCConfig
from .outputs import layout_box
from .touch import TouchMapping, resolve_touchscreens, touchscreens
from .types import LabWCRule, Output


def _load_rules(key: str, /) -> list[LabWCRule]:
    rules_file = BATOCERA_SHARE_DIR / 'labwc' / f'{key}.labwc-rules.yml'

    if not rules_file.exists():
        return []

    from batocera_common.yaml import safe_load_yaml12

    return safe_load_yaml12(rules_file, list[LabWCRule]) or []


def _get_output(output: Output, primary: str, secondary: str, tertiary: str, /) -> str:
    match output:
        case 'primary':
            return primary
        case 'secondary':
            return secondary
        case 'tertiary':
            return tertiary
        case 'primary|secondary':
            return primary or secondary
        case 'secondary|primary':  # pragma: no branch
            return secondary or primary


def _apply_rules(config: LabWCConfig, rules: list[LabWCRule], primary: str, secondary: str, tertiary: str, /) -> None:
    for rule in rules:
        identifier = rule.get('identifier')
        title = rule.get('title')

        if identifier is None and title is None:
            raise ValueError("Each rule must have at least an 'identifier' or a 'title'.")

        for action in rule['actions']:
            window_rule = config.window_rule(identifier=identifier, title=title)

            match action['name']:
                case 'MoveToOutput':
                    output = _get_output(action['output'], primary, secondary, tertiary)
                    if action.get('remove_if_missing', False):
                        window_rule.move_to_output(output or None)
                    elif output:
                        window_rule.move_to_output(output)
                case 'FocusOutput':
                    output = _get_output(action['output'], primary, secondary, tertiary)
                    if action.get('remove_if_missing', False):
                        window_rule.focus_output(output or None)
                    elif output:
                        window_rule.focus_output(output)
                case 'ToggleFullscreen':
                    window_rule.toggle_fullscreen(action.get('value', True))
                case 'SpanOutputs':  # pragma: no branch
                    # labwc shrinks a new window to one output, so size it over the whole layout afterwards
                    window_rule.span(layout_box((primary, secondary)) if primary and secondary else None)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--config-path', type=Path, default=RC_XML, help='path to rc.xml', metavar='PATH')
    parser.add_argument('--reconfigure', action='store_true', help='reload configuration in LabWC')
    parser.add_argument('--primary', type=str, help='primary output screen')
    parser.add_argument('--secondary', type=str, help='secondary output screen')
    parser.add_argument('--tertiary', type=str, default='', help='tertiary output screen')
    parser.add_argument(
        '--touchscreen-outputs',
        nargs='+',
        metavar='OUTPUT',
        help='map the touchscreens to these outputs, primary first (give the rule set before this option)',
    )
    parser.add_argument(
        '--controlcenter', type=str, metavar='OUTPUT', help='output for the control center (it picks its own screen)'
    )
    parser.add_argument(
        'rule_set',
        type=str,
        nargs='?',
        metavar='RULE-SET',
        help='rule set to apply (default: _global)',
    )

    args = parser.parse_args()

    if (
        args.rule_set is None
        and args.reconfigure
        and args.primary is None
        and args.secondary is None
        and args.touchscreen_outputs is None
        and args.controlcenter is None
    ):
        LabWCConfig.reconfigure()
        return

    config = LabWCConfig(args.config_path)

    if args.primary is not None and args.secondary is not None:
        rules = _load_rules('_global' if args.rule_set is None else args.rule_set)
        _apply_rules(config, rules, args.primary, args.secondary, args.tertiary)

    if args.controlcenter:
        config.window_rule(identifier='es-controlcenter').move_to_output(args.controlcenter)

    if args.touchscreen_outputs is not None:
        outputs = [output for output in args.touchscreen_outputs if output]
        if outputs:
            mappings = resolve_touchscreens(outputs, touchscreens())
        else:
            print('No primary output set. Skipping touchscreen configuration.')
            mappings: list[TouchMapping] = []
        config.set_touchscreens([(mapping.device, mapping.output, mapping.rotation) for mapping in mappings])

    config.save()

    if args.reconfigure:
        config.reconfigure()


if __name__ == '__main__':
    main()
