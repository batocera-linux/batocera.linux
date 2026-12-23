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

from contextlib import asynccontextmanager
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, NewType, Self, overload

if TYPE_CHECKING:
    from _typeshed import StrPath
    from collections.abc import AsyncGenerator, Callable, Generator, Iterator, Sequence


ShortGameID = NewType('ShortGameID', str)


def _short_name_from_path(path: str | Path) -> ShortGameID:
    redname = Path(path).stem.lower()
    inpar = False
    inblock = False
    ret = ''
    for c in redname:
        if not inpar and not inblock and ((c >= 'a' and c <= 'z') or (c >= '0' and c <= '9')):
            ret += c
        elif c == '(':
            inpar = True
        elif c == ')':
            inpar = False
        elif c == '[':
            inblock = True
        elif c == ']':
            inblock = False
    return ShortGameID(ret)


class Rom(Path):
    __slots__ = ('_prepared', '_source')

    _source: Path
    _prepared: Path | None

    def __new__(cls, source: Path, prepared: Path | None, /) -> Self:
        return super().__new__(cls)

    def __init__(self, source: Path, prepared: Path | None, /) -> None:
        super().__init__(source if prepared is None else prepared)
        self._source = source
        self._prepared = prepared

    @property
    def id(self) -> str:
        return self._source.stem

    @property
    def short_id(self) -> ShortGameID:
        if (short_id := self.prepared_short_id) is not None:
            return short_id

        return self.source_short_id

    @property
    def source_short_id(self) -> ShortGameID:
        return _short_name_from_path(self._source)

    @property
    def prepared_short_id(self) -> ShortGameID | None:
        if self._prepared is None:
            return None

        return _short_name_from_path(self._prepared)

    @property
    def source(self) -> Path:
        return self._source

    @property
    def prepared(self) -> Path | None:
        return self._prepared

    @property
    def parent(self) -> Path:  # pyrefly: ignore[bad-override]
        return Path(super().parent)

    def with_segments(self, *args: StrPath) -> Path:  # pyrefly: ignore[bad-override]
        return Path(*args)

    if TYPE_CHECKING:
        # Since we override with_segments() to always return a path (rather than Rom), we
        # have to make sure the type-checker knows that's what's going to happen. These
        # are all of the methods from PurePath and Path that return Self changed to
        # return Path.

        def __truediv__(self, key: StrPath) -> Path: ...  # pyrefly: ignore[bad-override]
        def __rtruediv__(self, key: StrPath) -> Path: ...  # pyrefly: ignore[bad-override]
        def relative_to(self, other: StrPath, *, walk_up: bool = False) -> Path: ...  # pyrefly: ignore[bad-override]
        def with_name(self, name: str) -> Path: ...  # pyrefly: ignore[bad-override]
        def with_stem(self, stem: str) -> Path: ...  # pyrefly: ignore[bad-override]
        def with_suffix(self, suffix: str) -> Path: ...  # pyrefly: ignore[bad-override]
        def joinpath(self, *other: StrPath) -> Path: ...  # pyrefly: ignore[bad-override]

        @property
        def parents(self) -> Sequence[Path]: ...  # pyrefly: ignore[bad-override]

        def glob(  # pyrefly: ignore[bad-override]
            self,
            pattern: str,
            *,
            case_sensitive: bool | None = None,
            recurse_symlinks: bool = False,
        ) -> Iterator[Path]: ...
        def rglob(  # pyrefly: ignore[bad-override]
            self,
            pattern: str,
            *,
            case_sensitive: bool | None = None,
            recurse_symlinks: bool = False,
        ) -> Iterator[Path]: ...
        def iterdir(self) -> Generator[Path]: ...  # pyrefly: ignore[bad-override]
        @overload
        def move_into[P: PurePath](self, target_dir: P) -> P: ...  # pyright: ignore[reportNoOverloadImplementation, reportOverlappingOverload]  # pyrefly: ignore[bad-override]
        @overload
        def move_into(self, target_dir: StrPath) -> Path: ...
        @overload
        def move[P: PurePath](self, target: P) -> P: ...  # pyright: ignore[reportNoOverloadImplementation, reportOverlappingOverload]  # pyrefly: ignore[bad-override]
        @overload
        def move(self, target: StrPath) -> Path: ...
        @overload
        def copy_into[P: PurePath](  # pyright: ignore[reportNoOverloadImplementation, reportOverlappingOverload]  # pyrefly: ignore[bad-override]
            self,
            target_dir: P,
            *,
            follow_symlinks: bool = True,
            preserve_metadata: bool = False,
        ) -> P: ...
        @overload
        def copy_into(
            self,
            target_dir: StrPath,
            *,
            follow_symlinks: bool = True,
            preserve_metadata: bool = False,
        ) -> Path: ...
        @overload
        def copy[P: PurePath](  # pyright: ignore[reportNoOverloadImplementation, reportOverlappingOverload]  # pyrefly: ignore[bad-override]
            self,
            target: P,
            *,
            follow_symlinks: bool = True,
            preserve_metadata: bool = False,
        ) -> P: ...
        @overload
        def copy(
            self,
            target: StrPath,
            *,
            follow_symlinks: bool = True,
            preserve_metadata: bool = False,
        ) -> Path: ...
        def readlink(self) -> Path: ...  # pyrefly: ignore[bad-override]
        def rename(self, target: StrPath) -> Path: ...  # pyrefly: ignore[bad-override]
        def replace(self, target: StrPath) -> Path: ...  # pyrefly: ignore[bad-override]
        def resolve(self, strict: bool = False) -> Path: ...  # pyrefly: ignore[bad-override]
        def absolute(self) -> Path: ...  # pyrefly: ignore[bad-override]
        def expanduser(self) -> Path: ...  # pyrefly: ignore[bad-override]
        def walk(  # pyrefly: ignore[bad-override]
            self,
            top_down: bool = True,
            on_error: Callable[[OSError], object] | None = None,
            follow_symlinks: bool = False,
        ) -> Iterator[tuple[Path, list[str], list[str]]]: ...

    @classmethod
    def cwd(cls) -> Path:  # pyrefly: ignore[bad-override]
        return Path.cwd()

    @classmethod
    @asynccontextmanager
    async def prepare(
        cls,
        source: Path,
        /,
        *,
        writable_dir: Path | None = None,
        needs_overlayfs: Callable[[Path], bool] | None = None,
    ) -> AsyncGenerator[Self]:
        if source.suffix == '.squashfs':
            from .fs.squashfs import mount_squashfs

            async with mount_squashfs(source) as squashfs_mounted:
                # Decided post-mount: whether a rom needs an overlay can depend on its layout, not
                # just its filename (see rpcs3's dev_hdd0/game detection).
                if writable_dir is None or needs_overlayfs is None or not needs_overlayfs(squashfs_mounted):
                    yield cls(source, squashfs_mounted)
                else:
                    from .fs.overlayfs import mount_overlayfs

                    async with mount_overlayfs(squashfs_mounted, writable_dir, required=False) as overlay_mounted:
                        yield cls(source, overlay_mounted)
        else:
            yield cls(source, None)
