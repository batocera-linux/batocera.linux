#!/usr/bin/env python3

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class PackageInfo:
    buildroot_name: str
    version: str
    pypi_name: str
    is_python_package: bool
    dependencies: list[str]
    github_url: str | None


_VERSION_RE = re.compile(r'^(\w+)_VERSION\s*=\s*(.+?)\s*$')
_SOURCE_RE = re.compile(r'^(\w+)_SOURCE(?:_PYPI)?\s*=\s*(.+?)\s*$')
_DEPS_RE = re.compile(r'^(\w+)_DEPENDENCIES\s*[+:?]?=\s*(.*)$')
_GITHUB_SITE_RE = re.compile(r'^\$\(call github,([^,]+),([^,]+),')
_SITE_RE = re.compile(r'^(\w+)_SITE\s*=\s*(.+?)\s*$')
_PYPI_SOURCE_RE = re.compile(r'^(.+)-\$\(\w+_VERSION\)\..+$')
_COMMIT_HASH_RE = re.compile(r'^[0-9a-f]{7,40}$')
_PYTHON_EVAL_RE = re.compile(r'\$\(eval \$\((local-)?(host-)?python-package\)\)')
_PYTHON_PACKAGE_EXCEPTIONS = {'python-gobject'}
_MK_ASSIGNMENT_RE = re.compile(r'^(\w+)\s*=\s*(.*?)\s*$')
_MK_VARIABLE_RE = re.compile(r'\$\((\w+)\)')
_CONFIG_SELECT_RE = re.compile(r'^select\s+(BR2_PACKAGE_[A-Z0-9_]+)\b')
_CONFIG_EXPR_TOKEN_RE = re.compile(r'BR2_PACKAGE_[A-Z0-9_]+|&&|\|\||!|[()]')

_CONSTRAINT_BLOCK_RE = re.compile(
    r'(constraint-dependencies\s*=\s*\[)[^\]]*(\])',
    re.DOTALL,
)


def _find_repo_root(start: Path) -> Path:
    current = start.resolve()
    while current != current.parent:
        if (current / 'buildroot' / 'package').is_dir() and (current / 'package' / 'batocera').is_dir():
            return current
        current = current.parent
    msg = f'Could not find batocera.linux repo root from {start}'
    raise RuntimeError(msg)


def _find_mk_files(repo_root: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    for search_root in [
        repo_root / 'package' / 'batocera',
        repo_root / 'python-src',
        repo_root / 'buildroot' / 'package',
    ]:
        for mk_file in search_root.rglob('*.mk'):
            if mk_file.stem == mk_file.parent.name:
                files.setdefault(mk_file.stem, mk_file)
    return files


def _join_continued_lines(lines: list[str]) -> list[str]:
    result: list[str] = []
    current = ''
    for line in lines:
        stripped = line.rstrip()
        if stripped.endswith('\\'):
            current += stripped[:-1] + ' '
        else:
            current += stripped
            result.append(current)
            current = ''
    if current:
        result.append(current)
    return result


def _expand_mk_variables(value: str, variables: dict[str, str], expanding: frozenset[str] = frozenset()) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in variables:
            return match.group(0)
        if name in expanding:
            msg = f'Circular makefile variable reference: {name}'
            raise RuntimeError(msg)
        return _expand_mk_variables(variables[name], variables, expanding | {name})

    return _MK_VARIABLE_RE.sub(replace, value)


def _parse_mk_file(mk_path: Path, package_name: str) -> list[PackageInfo]:
    text = mk_path.read_text()
    base_prefix = package_name.upper().replace('-', '_')

    is_python_package = bool(_PYTHON_EVAL_RE.search(text)) or package_name in _PYTHON_PACKAGE_EXCEPTIONS

    lines = _join_continued_lines(text.splitlines())
    variables = {
        match.group(1): match.group(2) for line in lines if (match := _MK_ASSIGNMENT_RE.match(line.partition('#')[0]))
    }

    version = ''
    source = ''
    site = ''
    dep_tokens_by_prefix: dict[str, list[str]] = {}

    for line in lines:
        if not version:
            m = _VERSION_RE.match(line)
            if m and m.group(1) == base_prefix:
                version = m.group(2).strip()

        if not source:
            m = _SOURCE_RE.match(line)
            if m and m.group(1) == base_prefix:
                source = m.group(2).strip()

        if not site:
            m = _SITE_RE.match(line)
            if m and m.group(1) == base_prefix:
                site = m.group(2).strip()

        m = _DEPS_RE.match(line)
        if m:
            prefix = m.group(1)
            if prefix in (base_prefix, f'HOST_{base_prefix}'):
                tokens = m.group(2).split()
                dep_tokens_by_prefix.setdefault(prefix, []).extend(
                    t for t in tokens if '$(' not in t and not t.startswith('#')
                )

    version = _expand_mk_variables(version, variables)

    pypi_name = package_name
    if source:
        sm = _PYPI_SOURCE_RE.match(source)
        if sm:
            pypi_name = sm.group(1).replace('_', '-')

    github_url: str | None = None
    if site:
        gm = _GITHUB_SITE_RE.match(site)
        if gm:
            github_url = f'git+https://github.com/{gm.group(1)}/{gm.group(2)}.git'

    results: list[PackageInfo] = []
    if not dep_tokens_by_prefix:
        results.append(
            PackageInfo(
                buildroot_name=package_name,
                version=version,
                pypi_name=pypi_name,
                is_python_package=is_python_package,
                dependencies=[],
                github_url=github_url,
            )
        )
    else:
        results.extend(
            PackageInfo(
                buildroot_name=package_name,
                version=version,
                pypi_name=pypi_name,
                is_python_package=is_python_package,
                dependencies=dep_tokens,
                github_url=github_url,
            )
            for dep_tokens in dep_tokens_by_prefix.values()
        )

    return results


def _positive_package_symbols(expression: str) -> list[str]:
    symbols: list[str] = []
    negated_groups = [False]
    negate_next = False
    for token in _CONFIG_EXPR_TOKEN_RE.findall(expression):
        if token == '!':
            negate_next = not negate_next
        elif token == '(':
            negated_groups.append(negated_groups[-1] ^ negate_next)
            negate_next = False
        elif token == ')':
            if len(negated_groups) > 1:
                negated_groups.pop()
            negate_next = False
        elif token in ('&&', '||'):
            negate_next = False
        else:
            if not (negated_groups[-1] ^ negate_next):
                symbols.append(token)
            negate_next = False
    return symbols


def _parse_config_dependencies(config_path: Path) -> list[str]:
    if not config_path.is_file():
        return []

    dependencies: list[str] = []
    for line in _join_continued_lines(config_path.read_text().splitlines()):
        statement = line.partition('#')[0].strip()
        if match := _CONFIG_SELECT_RE.match(statement):
            symbols = [match.group(1)]
        elif statement.startswith('depends on '):
            symbols = _positive_package_symbols(statement.removeprefix('depends on '))
        else:
            continue

        dependencies.extend(symbol.removeprefix('BR2_PACKAGE_').lower().replace('_', '-') for symbol in symbols)

    return dependencies


def _resolve_python_deps(mk_files: dict[str, Path], package_names: list[str]) -> dict[str, PackageInfo]:
    roots: dict[str, Path] = {}
    for package_name in package_names:
        mk_path = mk_files.get(package_name) or mk_files.get(f'python-{package_name}')
        if mk_path is None:
            msg = f'Could not find .mk file for package: {package_name}'
            raise RuntimeError(msg)
        roots[mk_path.stem] = mk_path

    visited = set(roots)
    pending = list(roots.values())
    resolved: dict[str, PackageInfo] = {}
    while pending:
        current = pending.pop()
        infos = _parse_mk_file(current, current.stem)
        if current.stem not in roots and infos[0].is_python_package:
            resolved[current.stem] = infos[0]

        dependencies = [token for info in infos for token in info.dependencies]
        dependencies.extend(_parse_config_dependencies(current.with_name('Config.in')))
        for token in dependencies:
            name = token.removeprefix('host-')
            if name in visited:
                continue

            visited.add(name)
            if dep_mk := mk_files.get(name):
                pending.append(dep_mk)

    return resolved


def _format_requirement(info: PackageInfo) -> str:
    if info.github_url and _COMMIT_HASH_RE.match(info.version):
        return f'{info.pypi_name} @ {info.github_url}@{info.version}'
    return f'{info.pypi_name}=={info.version}'


def _find_workspace_members(repo_root: Path) -> list[Path]:
    pyproject_path = repo_root / 'pyproject.toml'
    with pyproject_path.open('rb') as f:
        data = tomllib.load(f)

    member_patterns: list[str] = data.get('tool', {}).get('uv', {}).get('workspace', {}).get('members', [])
    exclude_patterns: list[str] = data.get('tool', {}).get('uv', {}).get('workspace', {}).get('exclude', [])

    excluded: set[Path] = {repo_root / 'python-src' / 'pytest-batocera'}
    for pattern in exclude_patterns:
        excluded.update(repo_root.glob(pattern))

    members: list[Path] = []
    for pattern in member_patterns:
        members.extend(
            path
            for path in sorted(repo_root.glob(pattern))
            if path.is_dir() and (path / 'pyproject.toml').exists() and path not in excluded
        )

    return members


def _get_buildroot_name(member_dir: Path) -> str:
    with (member_dir / 'pyproject.toml').open('rb') as f:
        data = tomllib.load(f)
    name = data['project']['name']

    if name == 'batocera-common':
        return f'python-{name}'

    if name == 'pygobject':
        return 'python-gobject'

    return data['project']['name']


def _parse_existing_constraints(repo_root: Path) -> list[str]:
    pyproject_path = repo_root / 'pyproject.toml'
    with pyproject_path.open('rb') as f:
        data = tomllib.load(f)
    return data.get('tool', {}).get('uv', {}).get('constraint-dependencies', [])


def _normalize_name(name: str) -> str:
    return re.sub(r'[-_.]+', '-', name).lower()


def _derive_constraints(repo_root: Path) -> list[str]:
    members = _find_workspace_members(repo_root)
    package_names = [_get_buildroot_name(member_dir) for member_dir in members]
    resolved = _resolve_python_deps(_find_mk_files(repo_root), package_names)

    return sorted(
        (_format_requirement(info) for info in resolved.values()),
        key=str.casefold,
    )


def _check(repo_root: Path) -> bool:
    existing = _parse_existing_constraints(repo_root)
    derived = _derive_constraints(repo_root)

    print(derived)

    existing_map: dict[str, str] = {}
    for req in existing:
        name = _normalize_name(req.split('==')[0].split('@')[0].strip())
        existing_map[name] = req

    derived_map: dict[str, str] = {}
    for req in derived:
        name = _normalize_name(req.split('==')[0].split('@')[0].strip())
        derived_map[name] = req

    ok = True

    for name, req in sorted(derived_map.items()):
        if name not in existing_map:
            print(f'missing constraint: {req}')
            ok = False
        elif _normalize_name(existing_map[name]) != _normalize_name(req):
            print(f'mismatch: expected {req!r}, got {existing_map[name]!r}')
            ok = False

    for name, req in sorted(existing_map.items()):
        if name not in derived_map:
            print(f'stale constraint: {req}')
            ok = False

    if ok:
        print('All constraints are in sync.')

    return ok


def _sync(repo_root: Path) -> None:
    derived = _derive_constraints(repo_root)

    pyproject_path = repo_root / 'pyproject.toml'
    text = pyproject_path.read_text()

    lines = [f'    "{req}",' for req in derived]
    replacement = r'\1' + '\n' + '\n'.join(lines) + '\n' + r'\2'

    new_text = _CONSTRAINT_BLOCK_RE.sub(replacement, text, count=1)

    if new_text == text:
        print('No changes needed.')
    else:
        pyproject_path.write_text(new_text)
        print('Updated constraint-dependencies in pyproject.toml')


def main() -> None:
    parser = argparse.ArgumentParser(description='Sync constraint-dependencies with buildroot package versions.')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true', help='Check that constraints match buildroot versions.')
    group.add_argument('--sync', action='store_true', help='Update constraints to match buildroot versions.')
    args = parser.parse_args()

    repo_root = _find_repo_root(Path.cwd())

    if args.check:
        if not _check(repo_root):
            sys.exit(1)
    else:
        _sync(repo_root)


if __name__ == '__main__':
    main()
