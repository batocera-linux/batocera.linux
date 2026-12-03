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

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from batocera_common.paths import BATOCERA_SHARE_DIR
from batocera_labwc.cli import main
from batocera_labwc.config import LabWCConfig
from batocera_labwc.outputs import Box
from batocera_labwc.touch import TouchMapping

if TYPE_CHECKING:
    from collections.abc import Callable

    from pyfakefs.fake_filesystem import FakeFilesystem
    from pytest_mock import MockerFixture

pytestmark = pytest.mark.usefixtures('fake_fs')

_MINIMAL_RC_XML = """\
<?xml version='1.0' encoding='utf-8'?>
<labwc_config>
</labwc_config>
"""

_RULE_SETS: dict[str, str] = {
    '_global': """\
- identifier: emulationstation
  actions:
    - name: FocusOutput
      output: primary
    - name: MoveToOutput
      output: primary
- identifier: batocera-backglass-window
  actions:
    - name: MoveToOutput
      output: secondary
      remove_if_missing: true
- title: Batocera Control Center
  actions:
    - name: MoveToOutput
      output: secondary
      remove_if_missing: true
""",
    'azahar': """\
- identifier: azahar
  actions:
    - name: MoveToOutput
      output: primary
- identifier: azahar
  title: "*Secondary Window*"
  actions:
    - name: MoveToOutput
      output: secondary|primary
    - name: ToggleFullscreen
""",
    'vpinball': """\
- identifier: VPinballX_BGFX
  title: Visual Pinball Player
  actions:
    - name: MoveToOutput
      output: primary|secondary
- identifier: VPinballX_BGFX
  title: Visual Pinball Backglass
  actions:
    - name: MoveToOutput
      output: secondary|primary
- identifier: VPinballX_BGFX
  title: Visual Pinball Score View
  actions:
    - name: MoveToOutput
      output: tertiary
      remove_if_missing: true
    - name: FocusOutput
      output: primary
""",
    'plain_secondary': """\
- identifier: plain-app
  actions:
    - name: MoveToOutput
      output: secondary
""",
    'toggle_off': """\
- identifier: azahar
  actions:
    - name: ToggleFullscreen
      value: false
""",
    'focus_remove': """\
- identifier: emulationstation
  actions:
    - name: FocusOutput
      output: primary
      remove_if_missing: true
""",
    'plain_focus': """\
- identifier: emulationstation
  actions:
    - name: FocusOutput
      output: primary
""",
    'both_empty_primary_fallback': """\
- identifier: fallback-app
  actions:
    - name: MoveToOutput
      output: primary|secondary
      remove_if_missing: true
""",
    'both_empty_secondary_fallback': """\
- identifier: fallback-app
  actions:
    - name: MoveToOutput
      output: secondary|primary
      remove_if_missing: true
""",
    'span': """\
- identifier: drastic
  actions:
    - name: SpanOutputs
""",
    'invalid': """\
- actions:
    - name: MoveToOutput
      output: primary
""",
}


@pytest.fixture
def rc_path(fake_fs: FakeFilesystem) -> Path:
    path = Path('/userdata/system/.config/labwc/rc.xml')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_MINIMAL_RC_XML)
    return path


@pytest.fixture
def rules_dir(fake_fs: FakeFilesystem) -> Path:
    path = BATOCERA_SHARE_DIR / 'labwc'
    path.mkdir(parents=True, exist_ok=True)

    for key, contents in _RULE_SETS.items():
        (path / f'{key}.labwc-rules.yml').write_text(contents)

    return path


@pytest.fixture
def run_main(mocker: MockerFixture) -> Callable[..., None]:
    def _run(*argv: str) -> None:
        mocker.patch('sys.argv', ['batocera-labwc-config', *argv])
        main()

    return _run


def _find_rule(root: ET.Element[str], /, *, identifier: str | None = None, title: str | None = None) -> ET.Element[str]:
    attribute_query = ''

    if identifier is not None:
        attribute_query = f'[@identifier="{identifier}"]'

    if title is not None:
        attribute_query = f'{attribute_query}[@title="{title}"]'

    rule = root.find(f'./windowRules/windowRule{attribute_query}')

    if rule is None:
        raise AssertionError(f'window rule not found: identifier={identifier!r}, title={title!r}')

    return rule


def _action_output_name(rule: ET.Element[str], action_name: str) -> str | None:
    action = rule.find(f'./action[@name="{action_name}"]/output')

    return action.text if action is not None else None


def _output_name(rule: ET.Element[str]) -> str | None:
    return _action_output_name(rule, 'MoveToOutput')


def _focus_output_name(rule: ET.Element[str]) -> str | None:
    return _action_output_name(rule, 'FocusOutput')


def _has_fullscreen(rule: ET.Element[str]) -> bool:
    return rule.find('./action[@name="ToggleFullscreen"]') is not None


def _touch_elements(root: ET.Element[str]) -> list[ET.Element[str]]:
    return root.findall('./touch')


class TestMain:
    def test_reconfigure_only(
        self,
        run_main: Callable[..., None],
        mocker: MockerFixture,
    ) -> None:
        LabWCConfig = mocker.patch('batocera_labwc.cli.LabWCConfig')

        run_main('--reconfigure')

        LabWCConfig.reconfigure.assert_called_once_with()
        LabWCConfig.assert_not_called()

    def test_applies_global_rules_by_default(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
        mocker: MockerFixture,
    ) -> None:
        reconfigure = mocker.patch('batocera_labwc.cli.LabWCConfig.reconfigure')

        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'HDMI-A-1',
            '--secondary',
            'HDMI-A-2',
        )

        saved = ET.parse(rc_path).getroot()
        es_rule = _find_rule(saved, identifier='emulationstation')
        backglass = _find_rule(saved, identifier='batocera-backglass-window')
        bcc = _find_rule(saved, title='Batocera Control Center')

        assert _focus_output_name(es_rule) == 'HDMI-A-1'
        assert _output_name(es_rule) == 'HDMI-A-1'
        assert _output_name(backglass) == 'HDMI-A-2'
        assert _output_name(bcc) == 'HDMI-A-2'
        reconfigure.assert_not_called()

    def test_applies_named_rule_set(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'HDMI-A-1',
            '--secondary',
            'HDMI-A-2',
            'azahar',
        )

        saved = ET.parse(rc_path).getroot()
        primary = _find_rule(saved, identifier='azahar')
        secondary = _find_rule(saved, identifier='azahar', title='*Secondary Window*')

        assert _output_name(primary) == 'HDMI-A-1'
        assert _output_name(secondary) == 'HDMI-A-2'
        assert _has_fullscreen(secondary)

    def test_unknown_rule_set_applies_no_window_rules(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'HDMI-A-1',
            '--secondary',
            'HDMI-A-2',
            'missing',
        )

        assert ET.parse(rc_path).getroot().find('./windowRules') is None

    def test_empty_rules_yaml_applies_no_window_rules(
        self,
        rc_path: Path,
        fake_fs: FakeFilesystem,
        run_main: Callable[..., None],
    ) -> None:
        path = BATOCERA_SHARE_DIR / 'labwc' / '_global.labwc-rules.yml'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('')

        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'HDMI-A-1',
            '--secondary',
            'HDMI-A-2',
        )

        assert ET.parse(rc_path).getroot().find('./windowRules') is None

    def test_named_rule_set_falls_back_when_secondary_empty(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'HDMI-A-1',
            '--secondary',
            '',
            'azahar',
        )

        saved = ET.parse(rc_path).getroot()
        secondary = _find_rule(saved, identifier='azahar', title='*Secondary Window*')

        assert _output_name(_find_rule(saved, identifier='azahar')) == 'HDMI-A-1'
        assert _output_name(secondary) == 'HDMI-A-1'
        assert _has_fullscreen(secondary)

    def test_vpinball_rule_set_uses_output_fallbacks(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            '',
            '--secondary',
            'HDMI-A-2',
            'vpinball',
        )

        saved = ET.parse(rc_path).getroot()
        player = _find_rule(saved, identifier='VPinballX_BGFX', title='Visual Pinball Player')
        backglass = _find_rule(saved, identifier='VPinballX_BGFX', title='Visual Pinball Backglass')

        assert _output_name(player) == 'HDMI-A-2'
        assert _output_name(backglass) == 'HDMI-A-2'

    def test_vpinball_prefers_primary_when_both_present(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'HDMI-A-1',
            '--secondary',
            'HDMI-A-2',
            'vpinball',
        )

        saved = ET.parse(rc_path).getroot()
        player = _find_rule(saved, identifier='VPinballX_BGFX', title='Visual Pinball Player')
        backglass = _find_rule(saved, identifier='VPinballX_BGFX', title='Visual Pinball Backglass')

        assert _output_name(player) == 'HDMI-A-1'
        assert _output_name(backglass) == 'HDMI-A-2'

    def test_vpinball_score_view_on_tertiary(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'DP-1',
            '--secondary',
            'DP-3',
            '--tertiary',
            'DP-2',
            'vpinball',
        )

        saved = ET.parse(rc_path).getroot()
        score_view = _find_rule(saved, identifier='VPinballX_BGFX', title='Visual Pinball Score View')

        assert _output_name(score_view) == 'DP-2'
        assert _focus_output_name(score_view) == 'DP-1'

    def test_vpinball_score_view_move_removed_without_tertiary(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        run_main(
            '--config-path', str(rc_path), '--primary', 'DP-1', '--secondary', 'DP-3', '--tertiary', 'DP-2', 'vpinball'
        )
        run_main('--config-path', str(rc_path), '--primary', 'DP-1', '--secondary', 'DP-3', 'vpinball')

        saved = ET.parse(rc_path).getroot()
        score_view = _find_rule(saved, identifier='VPinballX_BGFX', title='Visual Pinball Score View')

        assert _output_name(score_view) is None
        assert _focus_output_name(score_view) == 'DP-1'

    def test_skips_move_when_secondary_empty_without_remove_if_missing(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        config = LabWCConfig(path=rc_path)
        config.window_rule(identifier='plain-app').move_to_output('HDMI-A-1')
        config.save()

        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'HDMI-A-1',
            '--secondary',
            '',
            'plain_secondary',
        )

        assert _output_name(_find_rule(ET.parse(rc_path).getroot(), identifier='plain-app')) == 'HDMI-A-1'

    def test_remove_if_missing_clears_move_when_secondary_empty(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        config = LabWCConfig(path=rc_path)
        config.window_rule(identifier='batocera-backglass-window').move_to_output('HDMI-A-2')
        config.save()

        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'HDMI-A-1',
            '--secondary',
            '',
        )

        saved = ET.parse(rc_path).getroot()

        assert _output_name(_find_rule(saved, identifier='batocera-backglass-window')) is None
        assert _output_name(_find_rule(saved, identifier='emulationstation')) == 'HDMI-A-1'

    def test_remove_if_missing_clears_focus_when_primary_empty(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        config = LabWCConfig(path=rc_path)
        config.window_rule(identifier='emulationstation').focus_output('HDMI-A-1')
        config.save()

        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            '',
            '--secondary',
            'HDMI-A-2',
            'focus_remove',
        )

        assert _focus_output_name(_find_rule(ET.parse(rc_path).getroot(), identifier='emulationstation')) is None

    def test_skips_focus_when_primary_empty_without_remove_if_missing(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        config = LabWCConfig(path=rc_path)
        config.window_rule(identifier='emulationstation').focus_output('HDMI-A-1')
        config.save()

        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            '',
            '--secondary',
            'HDMI-A-2',
            'plain_focus',
        )

        assert _focus_output_name(_find_rule(ET.parse(rc_path).getroot(), identifier='emulationstation')) == 'HDMI-A-1'

    @pytest.mark.parametrize('rule_set', ['both_empty_primary_fallback', 'both_empty_secondary_fallback'])
    def test_fallback_with_both_outputs_empty_clears_when_remove_if_missing(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
        rule_set: str,
    ) -> None:
        config = LabWCConfig(path=rc_path)
        config.window_rule(identifier='fallback-app').move_to_output('HDMI-A-1')
        config.save()

        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            '',
            '--secondary',
            '',
            rule_set,
        )

        assert _output_name(_find_rule(ET.parse(rc_path).getroot(), identifier='fallback-app')) is None

    def test_toggle_fullscreen_can_disable(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        config = LabWCConfig(path=rc_path)
        config.window_rule(identifier='azahar').toggle_fullscreen()
        config.save()

        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'HDMI-A-1',
            '--secondary',
            'HDMI-A-2',
            'toggle_off',
        )

        assert not _has_fullscreen(_find_rule(ET.parse(rc_path).getroot(), identifier='azahar'))

    def test_raises_when_rule_missing_identifier_and_title(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        with pytest.raises(ValueError, match="at least an 'identifier' or a 'title'"):
            run_main(
                '--config-path',
                str(rc_path),
                '--primary',
                'HDMI-A-1',
                '--secondary',
                'HDMI-A-2',
                'invalid',
            )

    def test_does_not_apply_rules_without_both_outputs(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
    ) -> None:
        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'HDMI-A-1',
        )

        assert ET.parse(rc_path).getroot().find('./windowRules') is None

    def test_span_outputs_covers_both_screens(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
        mocker: MockerFixture,
    ) -> None:
        layout_box = mocker.patch('batocera_labwc.cli.layout_box', return_value=Box(0, 0, 1024, 1536))

        run_main('--config-path', str(rc_path), '--primary', 'DSI-2', '--secondary', 'DSI-1', 'span')

        rule = _find_rule(ET.parse(rc_path).getroot(), identifier='drastic')

        layout_box.assert_called_once_with(('DSI-2', 'DSI-1'))
        move_to = rule.find('./action[@name="MoveTo"]')
        resize_to = rule.find('./action[@name="ResizeTo"]')
        assert move_to is not None
        assert resize_to is not None
        assert (move_to.get('x'), move_to.get('y')) == ('0', '0')
        assert (resize_to.get('width'), resize_to.get('height')) == ('1024', '1536')

    def test_span_outputs_removed_without_secondary(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
        mocker: MockerFixture,
    ) -> None:
        mocker.patch('batocera_labwc.cli.layout_box', return_value=Box(0, 0, 1024, 1536))
        run_main('--config-path', str(rc_path), '--primary', 'DSI-2', '--secondary', 'DSI-1', 'span')

        run_main('--config-path', str(rc_path), '--primary', 'DSI-2', '--secondary', '', 'span')

        rule = _find_rule(ET.parse(rc_path).getroot(), identifier='drastic')
        assert rule.find('./action[@name="MoveTo"]') is None
        assert rule.find('./action[@name="ResizeTo"]') is None

    def test_touchscreen_outputs_maps_resolved_touchscreens(
        self,
        rc_path: Path,
        run_main: Callable[..., None],
        mocker: MockerFixture,
    ) -> None:
        mocker.patch('batocera_labwc.cli.touchscreens', return_value=['bottom-touch', 'top-touch'])
        resolve = mocker.patch(
            'batocera_labwc.cli.resolve_touchscreens',
            return_value=[TouchMapping('bottom-touch', 'DSI-1', None), TouchMapping('top-touch', 'DP-1', 1)],
        )

        run_main('--config-path', str(rc_path), '--primary=DSI-1', '--touchscreen-outputs', 'DSI-1', 'DP-1', '')

        resolve.assert_called_once_with(['DSI-1', 'DP-1'], ['bottom-touch', 'top-touch'])
        root = ET.parse(rc_path).getroot()
        assert [(t.get('deviceName'), t.get('mapToOutput')) for t in _touch_elements(root)] == [
            ('bottom-touch', 'DSI-1'),
            ('top-touch', 'DP-1'),
        ]
        assert root.find('./libinput/device[@category="bottom-touch"]') is None
        assert root.findtext('./libinput/device[@category="top-touch"]/calibrationMatrix') == '0 -1 1 1 0 0'

    def test_touchscreen_outputs_without_primary_clears_mapping(
        self,
        rc_path: Path,
        run_main: Callable[..., None],
        mocker: MockerFixture,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        resolve = mocker.patch('batocera_labwc.cli.resolve_touchscreens')
        config = LabWCConfig(path=rc_path)
        config.set_touchscreens([('old-touch', 'HDMI-A-1', None)])
        config.save()

        run_main('--config-path', str(rc_path), '--touchscreen-outputs', '', '')

        resolve.assert_not_called()
        assert _touch_elements(ET.parse(rc_path).getroot()) == []
        assert 'No primary output set' in capsys.readouterr().out

    def test_reconfigure_after_save(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
        mocker: MockerFixture,
    ) -> None:
        reconfigure = mocker.patch('batocera_labwc.cli.LabWCConfig.reconfigure')

        run_main(
            '--config-path',
            str(rc_path),
            '--primary',
            'HDMI-A-1',
            '--secondary',
            'HDMI-A-2',
            '--reconfigure',
            'azahar',
        )

        saved = ET.parse(rc_path).getroot()

        assert _output_name(_find_rule(saved, identifier='azahar')) == 'HDMI-A-1'
        reconfigure.assert_called_once_with()

    def test_controlcenter_output_only(
        self,
        rc_path: Path,
        rules_dir: Path,
        run_main: Callable[..., None],
        mocker: MockerFixture,
    ) -> None:
        reconfigure = mocker.patch('batocera_labwc.cli.LabWCConfig.reconfigure')

        run_main('--config-path', str(rc_path), '--primary', 'HDMI-A-1', '--secondary', 'HDMI-A-2')
        run_main('--config-path', str(rc_path), '--reconfigure', '--controlcenter', 'HDMI-A-1')

        saved = ET.parse(rc_path).getroot()

        assert _output_name(_find_rule(saved, identifier='es-controlcenter')) == 'HDMI-A-1'
        assert _output_name(_find_rule(saved, identifier='emulationstation')) == 'HDMI-A-1'
        assert _output_name(_find_rule(saved, identifier='batocera-backglass-window')) == 'HDMI-A-2'
        reconfigure.assert_called_once_with()

    def test_save_only_when_no_outputs_or_touchscreen(
        self,
        rc_path: Path,
        run_main: Callable[..., None],
        mocker: MockerFixture,
    ) -> None:
        reconfigure = mocker.patch('batocera_labwc.cli.LabWCConfig.reconfigure')

        run_main('--config-path', str(rc_path))

        assert rc_path.read_text().startswith("<?xml version='1.0' encoding='utf-8'?>")
        assert ET.parse(rc_path).getroot().tag == 'labwc_config'
        reconfigure.assert_not_called()
