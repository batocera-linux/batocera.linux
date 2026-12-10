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

from pathlib import Path

import pytest

from batocera_common.key_value_config import KeyValueConfig

pytestmark = pytest.mark.usefixtures('fake_fs')


class TestKeyValueConfigGetSet:
    def test_set_and_get_item(self) -> None:
        config = KeyValueConfig()
        config['foo'] = 'bar'
        assert config['foo'] == 'bar'

    def test_setitem_coerces_non_string_values(self) -> None:
        config = KeyValueConfig()
        config['count'] = 42
        config['enabled'] = True
        assert config['count'] == '42'
        assert config['enabled'] == 'True'

    def test_get_with_default(self) -> None:
        config = KeyValueConfig()
        assert config.get('missing') is None
        assert config.get('missing', 'fallback') == 'fallback'

    def test_get_existing_key(self) -> None:
        config = KeyValueConfig()
        config['foo'] = 'bar'
        assert config.get('foo') == 'bar'
        assert config.get('foo', 'fallback') == 'bar'

    def test_contains(self) -> None:
        config = KeyValueConfig()
        config['foo'] = 'bar'
        assert 'foo' in config
        assert 'missing' not in config

    def test_delitem(self) -> None:
        config = KeyValueConfig()
        config['foo'] = 'bar'
        del config['foo']
        assert 'foo' not in config

    def test_preserves_key_case(self) -> None:
        config = KeyValueConfig()
        config['MixedCase'] = 'value'
        assert config['MixedCase'] == 'value'
        assert 'mixedcase' not in config


class TestKeyValueConfigReadWrite:
    def test_write_and_read_roundtrip(self) -> None:
        path = Path('/config.cfg')
        config = KeyValueConfig()
        config['a'] = '1'
        config['b'] = 'two'
        config.write(path)

        loaded = KeyValueConfig()
        loaded.read(path)

        assert loaded['a'] == '1'
        assert loaded['b'] == 'two'
        assert path.read_text() == 'a=1\nb=two\n'

    def test_write_with_separator(self) -> None:
        path = Path('/config.cfg')
        config = KeyValueConfig(separator=' ')
        config['key'] = 'value'
        config.write(path)

        assert path.read_text() == 'key = value\n'

    def test_read_missing_file_does_not_raise(self) -> None:
        config = KeyValueConfig()
        config.read(Path('/does/not/exist.cfg'))
        assert config.get('anything') is None

    def test_read_updates_existing_keys(self) -> None:
        path = Path('/config.cfg')
        path.write_text('from_file=yes\n', encoding='latin1')

        config = KeyValueConfig()
        config['from_file'] = 'no'
        config['other'] = 'kept'
        config.read(path)

        assert config['from_file'] == 'yes'
        assert config['other'] == 'kept'

    def test_read_utf8_content(self) -> None:
        path = Path('/config.cfg')
        path.write_text('name=café\n', encoding='utf-8')

        config = KeyValueConfig()
        config.read(path)

        assert config['name'] == 'café'

    def test_rewrite_preserves_bytes(self) -> None:
        path = Path('/config.cfg')
        original = b'utf8 = "caf\xc3\xa9"\nlatin1 = "caf\xe9"\n'
        path.write_bytes(original)

        for _ in range(3):
            KeyValueConfig(path, separator=' ').write()

        assert path.read_bytes() == original

    def test_write_non_latin1_value(self) -> None:
        path = Path('/config.cfg')
        config = KeyValueConfig()
        config['rom'] = 'ドラゴン.2mg'
        config['after'] = 'kept'
        config.write(path)

        assert path.read_text(encoding='utf-8') == 'rom=ドラゴン.2mg\nafter=kept\n'

    def test_read_without_path_raises(self) -> None:
        config = KeyValueConfig()

        with pytest.raises(ValueError, match='path must be provided'):
            config.read()

    def test_write_without_path_raises(self) -> None:
        config = KeyValueConfig()

        with pytest.raises(ValueError, match='path must be provided'):
            config.write()


class TestKeyValueConfigPathBound:
    def test_loads_on_init(self) -> None:
        path = Path('/config.cfg')
        path.write_text('key=value\n', encoding='latin1')

        config = KeyValueConfig(path)

        assert config['key'] == 'value'

    def test_write_uses_bound_path(self) -> None:
        path = Path('/nested/dir/config.cfg')
        config = KeyValueConfig(path)
        config['key'] = 'value'
        config.write()

        assert path.read_text() == 'key=value\n'
        assert path.parent.is_dir()

    def test_read_uses_bound_path(self) -> None:
        path = Path('/config.cfg')
        path.write_text('key=value\n', encoding='latin1')

        config = KeyValueConfig(path)
        config['key'] = 'stale'
        config.read()

        assert config['key'] == 'value'

    def test_bound_roundtrip_with_separator(self) -> None:
        path = Path('/configs/amiberry.conf')
        config = KeyValueConfig(path, separator=' ')
        config['default_quit_key'] = 'F9'
        config.write()

        loaded = KeyValueConfig(path, separator=' ')
        assert loaded['default_quit_key'] == 'F9'
        assert path.read_text() == 'default_quit_key = F9\n'

    def test_encoding_override_on_read(self) -> None:
        path = Path('/config.cfg')
        path.write_bytes(b'key=caf\xe9\n')

        config = KeyValueConfig()
        config.read(path, encoding='latin1')

        assert config['key'] == 'café'

    def test_encoding_from_instance(self) -> None:
        path = Path('/config.cfg')
        path.write_bytes(b'name=caf\xe9\n')

        config = KeyValueConfig(encoding='latin1')
        config.read(path)

        assert config['name'] == 'café'

    def test_missing_bound_file_on_init_does_not_raise(self) -> None:
        config = KeyValueConfig(Path('/does/not/exist.cfg'))

        assert config.get('anything') is None


class TestKeyValueConfigSection:
    def test_section_returns_matching_keys(self) -> None:
        config = KeyValueConfig()
        config['global.shader'] = 'crt'
        config['global.smooth'] = '1'
        config['nes.core'] = 'fceumm'

        assert config.section('global') == {'shader': 'crt', 'smooth': '1'}
        assert config.section('nes') == {'core': 'fceumm'}

    def test_section_items_is_iterator(self) -> None:
        config = KeyValueConfig()
        config['global.a'] = '1'
        config['global.b'] = '2'

        assert list(config.section_items('global')) == [('a', '1'), ('b', '2')]

    def test_section_skips_default_values_by_default(self) -> None:
        config = KeyValueConfig()
        config['sys.a'] = 'keep'
        config['sys.b'] = ''
        config['sys.c'] = 'default'
        config['sys.d'] = 'auto'

        assert config.section('sys') == {'a': 'keep'}

    def test_section_keep_defaults(self) -> None:
        config = KeyValueConfig()
        config['sys.a'] = 'keep'
        config['sys.b'] = ''
        config['sys.c'] = 'default'
        config['sys.d'] = 'auto'

        assert config.section('sys', keep_defaults=True) == {
            'a': 'keep',
            'b': '',
            'c': 'default',
            'd': 'auto',
        }

    def test_section_with_special_characters(self) -> None:
        config = KeyValueConfig()
        config['nes["Game Name"].shader'] = 'crt'
        config['nes["Game Name"].smooth'] = '1'
        config['nes.core'] = 'fceumm'

        assert config.section('nes["Game Name"]') == {'shader': 'crt', 'smooth': '1'}

    def test_section_with_folder_path(self) -> None:
        config = KeyValueConfig()
        config['snes.folder["/userdata/roms/snes"].ratio'] = 'core'
        config['snes.ratio'] = 'auto'

        assert config.section('snes.folder["/userdata/roms/snes"]', keep_defaults=True) == {
            'ratio': 'core',
        }

    def test_empty_section(self) -> None:
        config = KeyValueConfig()
        config['other.key'] = 'value'
        assert config.section('missing') == {}


class TestKeyValueConfigRemove:
    def test_remove_all_starting_with(self) -> None:
        config = KeyValueConfig()
        config['foo.a'] = '1'
        config['foo.b'] = '2'
        config['foobar'] = '3'
        config['bar'] = '4'

        config.remove_all_starting_with('foo')

        assert 'foo.a' not in config
        assert 'foo.b' not in config
        assert 'foobar' not in config
        assert config['bar'] == '4'

    def test_remove_section(self) -> None:
        config = KeyValueConfig()
        config['sys.a'] = '1'
        config['sys.b'] = '2'
        config['sysextra'] = '3'
        config['other'] = '4'

        config.remove_section('sys')

        assert 'sys.a' not in config
        assert 'sys.b' not in config
        assert config['sysextra'] == '3'
        assert config['other'] == '4'
