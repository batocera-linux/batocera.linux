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

import asyncio
import logging
import os
import sys
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from contextlib import AbstractAsyncContextManager, AbstractContextManager, AsyncExitStack, asynccontextmanager, chdir
from dataclasses import field, replace
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, Final, Self, cast

from batocera_common.asyncio import group_tasks, parallel
from batocera_common.dataclasses import cached_dataclass, cached_property
from batocera_common.dbus import Bus
from batocera_common.math import clamp
from batocera_common.paths import BIOS, CONFIGS, ROMS, SAVES

from .asyncio import script_caller
from .config.config import SystemConfig
from .config.metadata import get_games_meta_data
from .cpu import resolve_cpu_cluster
from .devices.controller import Controller, generate_sdl_game_controller_config
from .devices.evmapy import EvmapyManager
from .devices.gun import Gun, GunList, guns_need_crosses
from .devices.hotkeygen import HotkeygenManager
from .devices.mouse import prepare_mouse
from .devices.trackballspinner import TrackballSpinner, TrackballSpinnerList
from .devices.video import get_current_output, get_screens, prepare_resolution
from .devices.wheels import configure_wheels
from .draw.bezel import bezel_overlay
from .exceptions import UnknownEmulator
from .gamescope import game_resolution, gamescope_args, gamescope_available
from .paths import ES_GAMES_METADATA, ES_GUNS_ART_METADATA, PRECALIBRATION_DIR, SYSTEM_DECORATIONS, USER_DECORATIONS
from .plugin_manager import HookContext, PluginManager
from .rom import Rom, ShortGameID
from .savestates.manager import state_manager

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Container, Iterator, Mapping
    from types import TracebackType

    import aiohttp

    from .cli.arguments import Arguments
    from .command import Command
    from .config.config import Config
    from .config.es_settings import ESSettings
    from .devices.controller import Controllers
    from .devices.device import DeviceInfoMapping
    from .devices.gun import Guns
    from .devices.trackballspinner import TrackballSpinners
    from .profiler import Profiler
    from .types import BezelFiles, HotkeysContext, Resolution, ScreenInfo

_logger: Final = logging.getLogger(__name__)


def game_fills_screen_width(in_game_ratio: float, screen_ratio: float, /) -> bool:
    return in_game_ratio >= screen_ratio - 0.01


@asynccontextmanager
async def _exit_together[T](
    first: AbstractAsyncContextManager[T], second: AbstractAsyncContextManager[object], /
) -> AsyncGenerator[T]:
    # entered in order, but the exits are independent waits on other processes
    result = await first.__aenter__()
    try:
        await second.__aenter__()
    except BaseException:
        await first.__aexit__(*sys.exc_info())
        raise

    exc_info: tuple[type[BaseException] | None, BaseException | None, TracebackType | None] = (None, None, None)
    try:
        yield result
    except BaseException:
        exc_info = sys.exc_info()
        raise
    finally:
        for outcome in await asyncio.gather(
            first.__aexit__(*exc_info), second.__aexit__(*exc_info), return_exceptions=True
        ):
            if isinstance(outcome, BaseException):
                raise outcome


@cached_dataclass
class Emulator(AbstractAsyncContextManager['Emulator', bool | None], ABC):
    needs_sdl_game_controller_config: ClassVar[bool] = False
    # Default for the cpucluster setting: 'all', or 'fast' for emulators bound by one core.
    cpu_cluster: ClassVar[str] = 'all'
    needs_sdl_controller_db: ClassVar[bool] = False  # Override sdl_controller_db_path to write to a different path
    sdl_game_controller_config_ignore_buttons: ClassVar[Container[str] | None] = None

    config: SystemConfig
    profiler: Profiler = field(repr=False)

    # These are set in __post_init__
    system: str = field(init=False)
    fancy_system_name: str | None = field(init=False)
    game_info_path: Path = field(init=False)

    # These are set in __aenter__
    bus: Bus = field(init=False, default=cast('Bus', None), repr=False)
    rom: Rom = field(init=False, default=cast('Rom', None))
    metadata: dict[str, str] = field(init=False, default=cast('dict[str, str]', None), repr=False)
    controllers: Controllers = field(init=False, default=cast('Controllers', None), repr=False)
    guns: Guns = field(init=False, default=cast('Guns', None), repr=False)
    wheels: DeviceInfoMapping = field(init=False, default=cast('DeviceInfoMapping', None), repr=False)
    trackballs: TrackballSpinners = field(init=False, default=cast('TrackballSpinners', None), repr=False)
    spinners: TrackballSpinners = field(init=False, default=cast('TrackballSpinners', None), repr=False)
    resolution: Resolution = field(init=False, default=cast('Resolution', None), repr=False)
    output_resolution: Resolution = field(init=False, default=cast('Resolution', None), repr=False)

    __client_session: aiohttp.ClientSession | None = field(init=False, default=None, repr=False)
    __stack: AsyncExitStack = field(init=False, default_factory=AsyncExitStack, repr=False)
    __plugins: PluginManager = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.system = self.config.system
        self.fancy_system_name = self.config.cli_args.systemname
        self.game_info_path = self.config.cli_args.gameinfoxml
        self.__plugins = PluginManager(HookContext(self.config))

    async def __aenter__(self) -> Self:
        await self.__stack.__aenter__()

        self.__stack.push_async_callback(self.__close_client_session)

        # Started first so governors are switching while the rest of the launch is prepared
        self.__plugins.start()

        try:
            self.bus = await self.__stack.enter_async_context(Bus())

            self.rom = await self.__stack.enter_async_context(
                Rom.prepare(
                    self.config.rom,
                    writable_dir=self.writable_overlayfs_dir,
                    needs_overlayfs=self.needs_overlayfs,
                )
            )

            # Emulator subclasses may use the rom to calculate the save directory, so wait until this
            # point to create it
            self.saves_dir.mkdir(parents=True, exist_ok=True)

            trackballspinners: tuple[TrackballSpinnerList, TrackballSpinnerList]
            controllers, self.guns, trackballspinners, self.metadata, _ = await group_tasks(
                asyncio.to_thread(Controller.load_for_players, self.config.cli_args.players),
                asyncio.to_thread(self.get_all_guns),
                asyncio.to_thread(self.get_all_trackballspinners),
                asyncio.to_thread(self.get_games_metadata, ES_GAMES_METADATA),
                asyncio.to_thread(self.prepare_gun_precalibration),
            )
            self.trackballs, self.spinners = trackballspinners

            ((self.controllers, self.wheels), self.output_resolution) = await self.__stack.enter_async_context(
                parallel(
                    configure_wheels(self.config, controllers, self.metadata),
                    prepare_resolution(self.config.video_mode == 'default', self.target_video_mode),
                )
            )
            # inside gamescope the emulator only sees the game resolution, gamescope scales it to the output
            self.resolution = (
                game_resolution(self.config, self.output_resolution) if self.uses_gamescope else self.output_resolution
            )

            await self.__stack.enter_async_context(prepare_mouse(self.needs_mouse))

            return self
        except BaseException:
            try:
                await self.__stack.__aexit__(*sys.exc_info())
            finally:
                await self.__plugins.stop()
            raise

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
        /,
    ) -> bool | None:
        try:
            return await self.__stack.__aexit__(exc_type, exc_value, traceback)
        finally:
            # after the stack so the display mode is restored before a hook touches it
            await self.__plugins.stop()

    @property
    def name(self) -> str:
        return self.config.emulator

    @property
    def raw_core(self) -> str | None:
        return self.config.raw_core

    @property
    def core(self) -> str:
        return self.config.core

    @cached_property
    def rom_short_id(self) -> ShortGameID:
        return self.rom.source_short_id

    @property
    def render_config(self) -> Config:
        return self.config.render_config

    @property
    def es_settings(self) -> ESSettings:
        return self.config.es_settings

    @cached_property
    def sdl_controller_db_path(self) -> Path:
        return Path('/tmp/gamecontrollerdb.txt')

    @cached_property
    @abstractmethod
    def hotkeygen_context(self) -> HotkeysContext: ...

    @property
    def execution_path(self) -> Path | None:
        return None

    @cached_property
    def writable_overlayfs_dir(self) -> Path:
        # NOTE: self.rom IS NOT SET when this is first used, so self.config.rom MUST be used
        return SAVES / self.system / self.config.rom.stem

    @cached_property
    def roms_dir(self) -> Path:
        return ROMS / self.system

    @cached_property
    def bios_dir(self) -> Path:
        return BIOS / self.system

    @cached_property
    def config_dir(self) -> Path:
        return CONFIGS / self.name

    @cached_property
    def saves_dir(self) -> Path:
        return SAVES / self.system

    @cached_property
    def gun_precalibration_dir(self) -> Path:
        return PRECALIBRATION_DIR / self.system

    @property
    def target_video_mode(self) -> str:
        return self.config.video_mode

    @property
    def needs_mouse(self) -> bool:
        return False

    @property
    def handles_bezels(self) -> bool:
        return False

    @property
    def handles_hud(self) -> bool:
        return False

    @property
    def supports_gamescope(self) -> bool:
        return True

    @property
    def gamescope_exposes_wayland(self) -> bool:
        return False

    @cached_property
    def uses_gamescope(self) -> bool:
        if not self.supports_gamescope or not self.config.get_bool('gamescope'):
            return False

        if not gamescope_available():
            _logger.warning('gamescope is not available in this session, running without it')
            return False

        return True

    @property
    def wayland_session(self) -> bool:
        # gamescope hands its children an X11 display only, unless it exposes its Wayland socket
        if self.uses_gamescope:
            return self.gamescope_exposes_wayland
        return bool(os.environ.get('WAYLAND_DISPLAY'))

    def needs_overlayfs(self, rom: Path, /) -> bool:
        return False

    @cached_property
    def in_game_ratio(self) -> float:
        return 4 / 3

    @cached_property
    def guns_need_borders(self) -> bool:
        return any(gun.needs_borders for gun in self.guns)

    @cached_property
    def guns_borders_size(self) -> str | None:
        borders_size: str = self.config.get('controllers.guns.borderssize', 'medium')

        # overridden by specific options
        borders_mode = 'normal'
        if (config_borders_mode := (self.config.get('controllers.guns.bordersmode') or 'auto')) != 'auto':
            borders_mode = config_borders_mode
        if (config_borders_mode := (self.config.get('bordersmode') or 'auto')) != 'auto':
            borders_mode = config_borders_mode

        # others are gameonly and normal
        if borders_mode == 'hidden':
            return None

        if borders_mode == 'force':
            return borders_size

        if self.guns_need_borders:
            return borders_size

        return None

    @cached_property
    def gun_border_dimensions(self) -> tuple[int, int] | None:
        from .draw.gun_borders import get_gun_border_dimensions

        return get_gun_border_dimensions(self.guns_borders_size)

    @cached_property
    def guns_border_ratio(self) -> str | None:
        return self.config.get('controllers.guns.bordersratio', None)

    @cached_property
    def gun_borders_color(self) -> str:
        return self.config.get_str('controllers.guns.borderscolor', 'white').lower()

    @cached_property
    def guns_art_metadata(self) -> Mapping[str, str]:
        if ES_GUNS_ART_METADATA.exists():
            return self.get_games_metadata(ES_GUNS_ART_METADATA)

        _logger.info('metadata file not found : %s', ES_GUNS_ART_METADATA)
        return {}

    @property
    def guns_need_crosses(self) -> bool:
        return guns_need_crosses(self.guns)

    @cached_property
    def game_info(self) -> Mapping[str, str]:
        values: dict[str, str] = {}

        try:
            tree = ET.parse(self.game_info_path)
            root = tree.getroot()
            for child in root:
                for metadata in child:
                    values[metadata.tag] = metadata.text or ''
        except Exception:
            _logger.debug('An error occurred while reading ES metadata')

        return values

    @cached_property
    def decoration_id(self) -> str:
        return 'standalone'

    @cached_property
    def bezel(self) -> str | None:
        bezel = self.config.get_str('bezel', 'none')
        return None if not bezel or bezel == 'none' else bezel

    @cached_property
    def bezel_files(self) -> BezelFiles | None:
        # by order choose :
        # rom name in the system subfolder of the user directory (gb/mario.png)
        # rom name in the system subfolder of the system directory (gb/mario.png)
        # rom name in the user directory (mario.png)
        # rom name in the system directory (mario.png)
        # system name with special graphic in the user directory (gb-90.png)
        # system name in the user directory (gb.png)
        # system name with special graphic in the system directory (gb-90.png)
        # system name in the system directory (gb.png)
        # default name (default.png)
        # else return
        # mamezip files are for MAME-specific advanced artwork (bezels with overlays and backdrops, animated LEDs, etc)

        bezel = self.bezel

        if bezel is None:
            return None

        game_id = self.rom.stem

        def candidates() -> Iterator[tuple[Path, bool, Path | None]]:
            for root in (USER_DECORATIONS, SYSTEM_DECORATIONS):
                stem = Path(bezel).joinpath('games', self.system, f'{game_id}.png')
                yield root / stem, True, USER_DECORATIONS.joinpath(stem) if root == SYSTEM_DECORATIONS else None
            for root in (USER_DECORATIONS, SYSTEM_DECORATIONS):
                stem = Path(bezel).joinpath('games', f'{game_id}.png')
                yield root / stem, True, USER_DECORATIONS.joinpath(stem) if root == SYSTEM_DECORATIONS else None
            for root in (USER_DECORATIONS, SYSTEM_DECORATIONS):
                if self.decoration_id != '0':
                    yield root / bezel / 'systems' / f'{self.system}-{self.decoration_id}.png', False, None
                yield root / bezel / 'systems' / f'{self.system}.png', False, None
            for root in (USER_DECORATIONS, SYSTEM_DECORATIONS):
                yield root / bezel / f'default-{self.decoration_id}.png', True, None
                yield root / bezel / 'default.png', True, None

        for png, bezel_game, override in candidates():
            if png.exists():
                _logger.debug('Original bezel file used: %s', png)
                from .types import BezelFiles

                return BezelFiles(
                    png,
                    png.with_suffix('.info'),
                    (override or png).with_suffix('.lay'),
                    (override or png).with_suffix('.zip'),
                    bezel_game,
                )

        return None

    @cached_property
    def screens(self) -> asyncio.Future[list[ScreenInfo]]:
        return asyncio.ensure_future(get_screens(self.config))

    @property
    def client_session(self) -> aiohttp.ClientSession:
        if self.__client_session is None:
            import aiohttp

            self.__client_session = aiohttp.ClientSession()

        return self.__client_session

    async def __close_client_session(self) -> None:
        if self.__client_session is not None:
            await self.__client_session.close()

    def get_all_guns(self) -> GunList:
        if not self.config.use_guns:
            _logger.info('guns disabled.')
            return []

        return Gun.get_all(self.config)

    def get_all_trackballspinners(self) -> tuple[TrackballSpinnerList, TrackballSpinnerList]:
        if not self.config.use_trackballs and not self.config.use_spinners:
            _logger.info('trackballs/spinners disabled.')
            return ([], [])

        return TrackballSpinner.get_all()

    def get_games_metadata(self, metadata_file: Path) -> dict[str, str]:
        return get_games_meta_data(metadata_file, self.system, self.rom_short_id)

    def prepare_gun_precalibration(self) -> None:
        if not self.config.use_guns:
            _logger.info('guns disabled')
            return

        if self.gun_precalibration_dir.is_dir():
            self.precalibrate_guns()

    def precalibrate_guns(self) -> None:
        return None

    async def prepare_bezel(self) -> Path | None:
        if self.handles_bezels:
            _logger.debug('skipping bezels for emulator %s', self.name)
            return None

        bezel = self.bezel
        bezel_tattoo = self.config.get_str('bezel.tattoo', '0')
        bezel_qrcode = self.config.get_str('bezel.qrcode', '0')
        gun_borders_dimensions = self.gun_border_dimensions

        in_game_ratio = self.in_game_ratio
        if self.uses_gamescope:
            # gamescope fits the game window to the output, so the image is never wider than that window
            in_game_ratio = min(in_game_ratio, self.resolution.width / self.resolution.height)
        screen_ratio = self.output_resolution.width / self.output_resolution.height

        if (
            bezel is not None
            and gun_borders_dimensions is not None
            and game_fills_screen_width(in_game_ratio, screen_ratio)
        ):
            _logger.debug('the game image fills the screen width: gun borders without a bezel')
            bezel = None

        if (
            bezel is None
            and (not bezel_tattoo or bezel_tattoo == '0')
            and (not bezel_qrcode or bezel_qrcode == '0')
            and gun_borders_dimensions is None
        ):
            return None

        if bezel is None:
            # no bezel, generate a transparent one for the tatoo/gun borders ... and so on
            overlay_png_path = Path('/tmp/bezel_transhud_black.png')
            overlay_info_path = Path('/tmp/bezel_transhud_black.info')

            from .draw.pil import create_transparent_image

            create_transparent_image(overlay_png_path, self.output_resolution.width, self.output_resolution.height)

            overlay_info_path.write_text(
                f'{{ "width":{self.output_resolution.width}, "height":{self.output_resolution.height}, "opacity":1.0000000, "messagex":0.220000, "messagey":0.120000 }}'
            )
        else:
            _logger.debug('hud enabled. trying to apply the bezel %s', bezel)
            if self.bezel_files is None:
                _logger.debug('no bezel info file found')
                return None

            overlay_png_path = self.bezel_files.png
            overlay_info_path = self.bezel_files.info

        from .types import BezelInfo

        bezel_info = BezelInfo.load_from_json(overlay_info_path)
        bezel_width = bezel_info.width
        bezel_height = bezel_info.height

        if bezel_width is None or bezel_height is None:
            from .draw.pil import get_image_size

            bezel_width, bezel_height = get_image_size(overlay_png_path)
            _logger.info('bezel size read from %s', overlay_png_path)

        # max cover proportion and ratio distortion
        max_cover = 0.05  # 5%
        max_ratio_delta = 0.01

        bezel_ratio = bezel_width / bezel_height

        # on a narrower screen (16:10, 5:3) scale the bezel to the screen height and crop its sides
        bezel_stretch = self.config.get_bool('bezel_stretch')
        bezel_fit = (
            self.guns_borders_size is None
            and not bezel_stretch
            and 1.6 <= screen_ratio < bezel_ratio - max_ratio_delta
            and in_game_ratio < screen_ratio
        )
        if bezel_fit:
            cut = (bezel_width - bezel_height * screen_ratio) / 2
            bezel_width = round(bezel_height * screen_ratio)
            bezel_ratio = screen_ratio
            bezel_info = replace(
                bezel_info,
                left=None if bezel_info.left is None else round(bezel_info.left - cut),
                right=None if bezel_info.right is None else round(bezel_info.right - cut),
            )

        if self.guns_borders_size is None:
            # the screen and bezel ratio must be approximatly the same
            if abs(screen_ratio - bezel_ratio) > max_ratio_delta:
                _logger.debug(
                    'screen ratio (%(screen_ratio)s) is too far from the bezel one (%(bezel_ratio)s) : %(screen_ratio)s - %(bezel_ratio)s > %(max_ratio_delta)s',
                    {'screen_ratio': screen_ratio, 'bezel_ratio': bezel_ratio, 'max_ratio_delta': max_ratio_delta},
                )
                return None

            # the ingame image and the bezel free space must feet
            ## the bezel top and bottom cover must be minimum
            # in case there is a border, force it
            if bezel_info.top is not None and bezel_info.top / bezel_height > max_cover:
                _logger.debug(
                    'bezel top covers too much the game image : %s / %s > %s', bezel_info.top, bezel_height, max_cover
                )
                return None
            if bezel_info.bottom is not None and bezel_info.bottom / bezel_height > max_cover:
                _logger.debug(
                    'bezel bottom covers too much the game image : %s / %s > %s',
                    bezel_info.bottom,
                    bezel_height,
                    max_cover,
                )
                return None

        # if there is no information about top/bottom, assume default is 0

        ## the bezel left and right cover must be maximum
        img_height = bezel_height
        img_width = img_height * in_game_ratio

        if bezel_info.left is None:
            _logger.debug('bezel has no left info in %s', overlay_info_path)
            # assume default is 4/3 over 16/9
            infos_left = (bezel_width - (bezel_height / 3 * 4)) / 2
            if (
                self.guns_borders_size is None
                and abs((infos_left - ((bezel_width - img_width) / 2.0)) / img_width) > max_cover
            ):
                _logger.debug(
                    'bezel left covers too much the game image : %s / %s > %s',
                    infos_left - ((bezel_width - img_width) / 2.0),
                    img_width,
                    max_cover,
                )
                return None

        if bezel_info.right is None:
            _logger.debug('bezel has no right info in %s', overlay_info_path)
            # assume default is 4/3 over 16/9
            infos_right = (bezel_width - (bezel_height / 3 * 4)) / 2
            if (
                self.guns_borders_size is None
                and abs((infos_right - ((bezel_width - img_width) / 2.0)) / img_width) > max_cover
            ):
                _logger.debug(
                    'bezel right covers too much the game image : %s / %s > %s',
                    infos_right - ((bezel_width - img_width) / 2.0),
                    img_width,
                    max_cover,
                )
                return None

        if self.guns_borders_size is None:
            if (
                bezel_info.left is not None
                and abs((bezel_info.left - ((bezel_width - img_width) / 2.0)) / img_width) > max_cover
            ):
                _logger.debug(
                    'bezel left covers too much the game image : %s / %s > %s',
                    bezel_info.left - ((bezel_width - img_width) / 2.0),
                    img_width,
                    max_cover,
                )
                return None

            if (
                bezel_info.right is not None
                and abs((bezel_info.right - ((bezel_width - img_width) / 2.0)) / img_width) > max_cover
            ):
                _logger.debug(
                    'bezel right covers too much the game image : %s / %s > %s',
                    bezel_info.right - ((bezel_width - img_width) / 2.0),
                    img_width,
                    max_cover,
                )
                return None

        # if screen and bezel sizes doesn't match, resize
        if bezel_width != self.output_resolution.width or bezel_height != self.output_resolution.height:
            _logger.debug('bezel needs to be resized')
            output_png_file = Path('/tmp/bezel.png')
            try:
                from .draw.pil import fit_image, resize_image

                if bezel_fit:
                    fit_image(
                        overlay_png_path, output_png_file, self.output_resolution.width, self.output_resolution.height
                    )
                else:
                    resize_image(
                        overlay_png_path,
                        output_png_file,
                        self.output_resolution.width,
                        self.output_resolution.height,
                        stretch=bezel_stretch,
                    )
            except Exception as e:
                _logger.error('failed to resize the image %s', e)
                return None
            overlay_png_path = output_png_file

        if bezel_tattoo != '0':
            output_png_file = Path('/tmp/bezel_tattooed.png')

            from .draw.pil import add_tattoo_image

            add_tattoo_image(overlay_png_path, output_png_file, self.config)

            overlay_png_path = output_png_file

        if bezel_qrcode != '0' and (cheevos_id := self.game_info.get('cheevosId', '0')) != '0':
            output_png_file = Path('/tmp/bezel_qrcode.png')

            from .draw.pil import add_qr_code

            add_qr_code(overlay_png_path, output_png_file, cheevos_id, self.config.get_str('bezel.qrcode_corner', 'NE'))

            overlay_png_path = output_png_file

        # borders
        if gun_borders_dimensions is not None:
            _logger.debug('Draw gun borders')
            output_png_file = Path('/tmp/bezel_gunborders.png')
            _logger.debug('Gun border ratio = %s', self.guns_border_ratio)

            from .draw.gun_borders import create_gun_border_image

            create_gun_border_image(
                overlay_png_path,
                output_png_file,
                gun_borders_dimensions,
                self.guns_border_ratio,
                inner_color=self.gun_borders_color,
            )
            overlay_png_path = output_png_file

        _logger.debug('applying bezel %s', overlay_png_path)
        return overlay_png_path

    def prepare_hud_config(self, bezel: Path | None, /) -> Path:
        config_lines: list[str] = []

        if (mode := self.config.get('hud', 'none')) == 'none':
            config_lines.append('background_alpha=0')  # hide the background
        else:
            hud_position = 'bottom-left'
            if (hud_corner := self.config.get('hud_corner', '')) != '':
                if hud_corner == 'NW':
                    hud_position = 'top-left'
                elif hud_corner == 'NE':
                    hud_position = 'top-right'
                elif hud_corner == 'SE':
                    hud_position = 'bottom-right'

            # Font Scaling Calculations
            screen_height = self.resolution.height
            font_size = clamp(int(24 * (screen_height / 1080)), 12, 48)

            config_lines.extend(
                [
                    f'font_size={font_size}',
                    f'font_size_text={font_size}',
                    f'position={hud_position}',
                ]
            )

            # Bezel Offset Calculation
            if (self.config.get_str('bezel') or 'none') != 'none' and (
                (bezel is not None and bezel.exists()) or self.handles_bezels
            ):
                offset_x = 0
                active_game_width = int(screen_height * self.in_game_ratio)
                pillar_width = (self.resolution.width - active_game_width) // 2

                if pillar_width > 0:
                    # Push HUD inwards to clear the bezel column
                    if 'left' in hud_position:
                        offset_x = pillar_width + 10  # 10px extra margin inside the game window
                    elif 'right' in hud_position:
                        offset_x = -(pillar_width + 10)

                if offset_x != 0:
                    config_lines.append(f'offset_x={offset_x}')

            # predefined values
            if mode == 'perf':
                config_lines.extend(
                    [
                        'background_alpha=0.9',
                        'legacy_layout=false',
                        'custom_text=%GAMENAME%',
                        'custom_text=%SYSTEMNAME%',
                        'custom_text=%EMULATORCORE%',
                        'fps',
                        'gpu_name',
                        'engine_version',
                        'vulkan_driver',
                        'resolution',
                        'ram',
                        'gpu_stats',
                        'gpu_temp',
                        'cpu_stats',
                        'cpu_temp',
                        'core_load',
                    ]
                )
            elif mode == 'game':
                game_mode_font_size = clamp(int(32 * (screen_height / 1080)), 14, 64)

                config_lines.extend(
                    [
                        'background_alpha=0',
                        'legacy_layout=false',
                        f'font_size={game_mode_font_size}',
                        'custom_text=%GAMENAME%',
                        'custom_text=%SYSTEMNAME%',
                        'custom_text=%EMULATORCORE%',
                    ]
                )
            elif mode == 'custom' and (hud_custom := self.config.get_str('hud_custom')):
                config_lines.extend(hud_custom.replace(r'\n', '\n').splitlines())
            else:
                config_lines.append('background_alpha=0')  # hide the background

        emulator = self.name
        if emulator != self.core and self.core:
            emulator = f'{emulator}/{self.core}'

        game_name = self.game_info.get('name', '')
        game_thumbnail = self.game_info.get('thumbnail', '')

        config_path = Path('/var/run/hud.config')
        config_path.write_text(
            ('\n'.join(config_lines) + '\n')
            .replace('%SYSTEMNAME%', self.fancy_system_name or '')
            .replace('%GAMENAME%', game_name or '')
            .replace('%EMULATORCORE%', emulator or '')
            .replace('%THUMBNAIL%', game_thumbnail or '')
        )

        return config_path

    async def prepare_hud(self, command: Command, bezel: Path | None, /) -> None:
        if not self.config.get_bool('hud_support') or self.config.get('hud', 'none') == 'none':
            return

        hud_config = self.prepare_hud_config(bezel)
        command.update_env(
            MANGOHUD_DLSYM='1',
            MANGOHUD_CONFIGFILE=hud_config,
        )

        if not self.handles_hud:
            command.prepend_args('mangohud')

    def prepare_gun_help(self) -> None:
        try:
            from .draw.gun_help import generate_gun_help

            generate_gun_help(
                self.config.use_guns,
                self.guns,
                self.guns_art_metadata,
                self.resolution,
            )
        except Exception:
            _logger.exception('Failed to generate the gun help image')

    async def draw_gun_borders(self) -> None:
        if self.handles_bezels or self.config.get_bool('hud_support'):
            _logger.debug('skipping drawing gun borders for emulator %s', self.config.emulator)
            return

        gun_borders_dimensions = self.gun_border_dimensions
        if gun_borders_dimensions is not None:
            _logger.debug('using gun borders for emulator %s', self.name)

            try:
                from .draw.gun_borders import draw_gun_borders

                draw_gun_borders(
                    gun_borders_dimensions, self.gun_borders_color, self.guns_border_ratio, await get_current_output()
                )
            except Exception:
                _logger.exception('Failed to draw gun borders')

    def prepare_execution_path(self) -> AbstractContextManager[None]:
        # TODO: once all generators that call os.chdir directly are ported,
        # change this to use a nullcontext manager when execution_path is None.
        # For now, we always chdir to the current working directory if execution_path
        # is None so that the process is not left in a mounted squashfs directory
        # that prevents unmounting it later.
        execution_path = self.execution_path or Path.cwd()

        return chdir(execution_path)

    async def configure_windows(self) -> None:
        return None

    @abstractmethod
    async def configure(self) -> Command: ...

    def get_sdl_game_controller_config(self) -> str:
        return generate_sdl_game_controller_config(
            self.controllers, ignore_buttons=self.sdl_game_controller_config_ignore_buttons
        )

    def write_sdl_controller_db(self) -> None:
        self.sdl_controller_db_path.parent.mkdir(parents=True, exist_ok=True)
        self.sdl_controller_db_path.write_text(self.get_sdl_game_controller_config())

    async def before_run(self, command: Command, /) -> None:
        """Hook for subclasses or mixins to run code before the emulator is executed."""

    async def run(self) -> int:
        # SDL VSync is a big deal on OGA and RPi4
        os.environ.update({'SDL_RENDER_VSYNC': self.config.get_bool('sdlvsync', True, return_values=('1', '0'))})

        async with (
            script_caller(('gameStart', 'gameStop'), self.system, self.name, self.core, self.rom),
            _exit_together(
                EvmapyManager(self),
                HotkeygenManager(
                    self.bus,
                    state_manager(self.config).hotkeys_context(self.hotkeygen_context),
                    self.config.get_bool('exithotkeyonly'),
                    self.config.ui_mode,
                ),
            ) as evmapy_manager,
        ):
            with self.prepare_execution_path():
                if self.needs_sdl_controller_db:
                    self.write_sdl_controller_db()

                _, command = await group_tasks(self.configure_windows(), self.configure())

                if self.needs_sdl_game_controller_config:
                    command.update_env(SDL_GAMECONTROLLERCONFIG=self.get_sdl_game_controller_config())

                bezel = await self.prepare_bezel()
                await self.prepare_hud(command, bezel)

                if self.uses_gamescope:
                    if self.config.get_str('gamescope_fps_limit'):
                        # the WSI layer leaves DXVK and vkd3d to limit themselves, which they don't, so it paces them too
                        command.env.setdefault('GAMESCOPE_WSI_FRAME_LIMITER_AWARE', '0')
                    command.prepend_args(
                        *gamescope_args(
                            self.config, self.output_resolution, expose_wayland=self.gamescope_exposes_wayland
                        )
                    )

                async with bezel_overlay(bezel, self.output_resolution):
                    self.prepare_gun_help()

                    if self.config.use_guns and self.guns:
                        await self.draw_gun_borders()

                    await self.__plugins.ready()

                    with self.profiler.pause():
                        async with evmapy_manager.monitor_controllers():
                            command.cpu_affinity = resolve_cpu_cluster(
                                self.config.get_str('cpucluster', self.cpu_cluster)
                            )
                            await self.before_run(command)
                            state_manager(self.config).game_started()
                            return await command.run()

    @staticmethod
    def _load_class(emulator_name: str, /) -> type[Emulator]:
        from importlib.metadata import entry_points

        emulators = entry_points(group='batocera_launch.emulators')

        if emulator_name in emulators.names:
            try:
                return emulators[emulator_name].load()
            except Exception as e:
                raise UnknownEmulator from e

        raise UnknownEmulator

    @staticmethod
    def create(args: Arguments, profiler: Profiler, /) -> Emulator:
        system_config = SystemConfig.load(args)
        emulator_cls = Emulator._load_class(system_config.emulator)

        return emulator_cls(system_config, profiler)
