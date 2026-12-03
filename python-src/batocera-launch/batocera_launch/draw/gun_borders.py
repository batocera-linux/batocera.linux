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

import math
from typing import TYPE_CHECKING, Final, overload

if TYPE_CHECKING:
    from pathlib import Path

    from ..devices.x11 import Display

_BORDER_COLOR_VALUES: Final = {
    'white': 0xFFFFFF,
    'red': 0xFF0000,
    'green': 0x00FF00,
    'blue': 0x0000FF,
}

_BORDER_COLOR_RGB: Final = {
    'white': '#ffffff',
    'red': '#ff0000',
    'green': '#00ff00',
    'blue': '#0000ff',
    'black': '#000000',
}

_BORDER_PRESETS: Final = {
    'thin': (1, 0),
    'medium': (2, 0),
    'big': (2, 1),
}


@overload
def get_gun_border_dimensions(border_size: None, /) -> None: ...
@overload
def get_gun_border_dimensions(border_size: str, /) -> tuple[int, int]: ...
def get_gun_border_dimensions(border_size: str | None, /) -> tuple[int, int] | None:
    if border_size is not None:
        return _BORDER_PRESETS.get(border_size, (0, 0))

    return None


def create_gun_border_image(
    input_png: Path,
    output_path: Path,
    border_dimensions: tuple[int, int],
    border_ratio: str | None,
    /,
    *,
    inner_color: str = 'white',
    outer_color: str = 'black',
) -> None:
    # good default border that works in most circumstances is:
    #
    # 2% of the screen width in white.  Surrounded by 3% screen width of
    # black.  I have attached an example.  The black helps the lightgun detect
    # the border against a bright background behind the tv.
    #
    # The ideal solution is to draw the games inside the border rather than
    # overlap.  Then you can see the whole game.  The lightgun thinks that the
    # outer edge of the border is the edge of the game screen.  So you have to
    # make some adjustments in the lightgun settings to keep it aligned.  This
    # is why normally the border overlaps as it means that people do not need
    # to calculate an adjustment and is therefore easier.
    #
    # If all the games are drawn with the border this way then the settings
    # are static and the adjustment only needs to be calculated once.

    from PIL import Image, ImageDraw

    from .pil import get_image_size

    w, h = get_image_size(input_png)
    inner_percent, outer_percent = border_dimensions

    # Calculate new width for 4:3 aspect ratio if a widescreen resolution
    if abs(w / h - 4 / 3) < 0.01:
        new_w = w
    elif border_ratio == '4:3':
        new_w = int((4 / 3) * h)
    else:
        new_w = w

    # Calculate offset for centering the border image
    offset_x = (w - new_w) // 2

    # outer border
    outer_border_size = w * outer_percent // 100  # use only h to have homogen border size
    if outer_border_size < 1:  # minimal size
        outer_border_size = 0
    outer_shapes = [
        [(offset_x, 0), (offset_x + new_w, outer_border_size)],
        [(offset_x + new_w - outer_border_size, 0), (offset_x + new_w, h)],
        [(offset_x, h - outer_border_size), (offset_x + new_w, h)],
        [(offset_x, 0), (offset_x + outer_border_size, h)],
    ]

    # inner border
    inner_border_size = w * inner_percent // 100  # use only h to have homogen border size
    if inner_border_size < 1:  # minimal size
        inner_border_size = 1
    inner_shapes = [
        [
            (offset_x + outer_border_size, outer_border_size),
            (offset_x + new_w - outer_border_size, outer_border_size + inner_border_size),
        ],
        [
            (offset_x + new_w - outer_border_size - inner_border_size, outer_border_size),
            (offset_x + new_w - outer_border_size, h - outer_border_size),
        ],
        [
            (offset_x + outer_border_size, h - outer_border_size - inner_border_size),
            (offset_x + new_w - outer_border_size, h - outer_border_size),
        ],
        [
            (offset_x + outer_border_size, outer_border_size),
            (offset_x + outer_border_size + inner_border_size, h - outer_border_size),
        ],
    ]

    back = Image.open(input_png)

    new_image = Image.new('RGBA', (w, h), (0, 0, 0, 255))
    new_image.paste(back, (0, 0, w, h))

    new_image_draw = ImageDraw.Draw(new_image)

    for shape in outer_shapes:
        new_image_draw.rectangle(shape, fill=_BORDER_COLOR_RGB.get(outer_color, _BORDER_COLOR_RGB['black']))

    for shape in inner_shapes:
        new_image_draw.rectangle(shape, fill=_BORDER_COLOR_RGB.get(inner_color, _BORDER_COLOR_RGB['white']))

    new_image.save(output_path, mode='RGBA', format='PNG')


def _create_click_through_rectangle(display: Display, x: int, y: int, width: int, height: int, color: int, /) -> None:
    if width <= 0 or height <= 0:
        return

    from ..devices.x11 import ShapeKind, WindowAttributes, XSetWindowAttributes

    attributes = XSetWindowAttributes()
    attributes.background_pixel = color
    attributes.override_redirect = 1

    window = display.create_window(
        x,
        y,
        width,
        height,
        attributes_mask=WindowAttributes.back_pixel | WindowAttributes.ovrride_redirect,
        attributes=attributes,
    )
    empty_region = display.create_empty_region()
    window.set_window_shape_region(ShapeKind.input, 0, 0, empty_region)
    display.destroy_region(empty_region)
    window.map_raised()


def _draw_border(
    display: Display, offset_x: int, offset_y: int, width: int, height: int, thickness: int, color: int, /
) -> None:
    if thickness <= 0:
        return

    _create_click_through_rectangle(display, offset_x, offset_y, width, thickness, color)
    _create_click_through_rectangle(display, offset_x, offset_y + height - thickness, width, thickness, color)
    _create_click_through_rectangle(display, offset_x, offset_y + thickness, thickness, height - 2 * thickness, color)
    _create_click_through_rectangle(
        display,
        offset_x + width - thickness,
        offset_y + thickness,
        thickness,
        height - 2 * thickness,
        color,
    )


def draw_gun_borders(
    border_dimensions: tuple[int, int], border_color: str, border_ratio: str | None, output: str | None = None, /
) -> None:
    from ..devices.x11 import open_display

    inner_percent, outer_percent = border_dimensions

    with open_display() as display:
        # the X screen spans every output, so frame only the game's one
        monitor = next((m for m in display.monitors() if m.name == output), None) if output else None
        if monitor is not None:
            screen_x, screen_y, screen_width, screen_height = monitor.x, monitor.y, monitor.width, monitor.height
        else:
            screen_x, screen_y, screen_width, screen_height = 0, 0, display.screen_width, display.screen_height

        region_width = screen_width
        region_offset_x = screen_x

        if border_ratio == '4:3':
            region_width = min(int(screen_height / 3 * 4), screen_width)
            region_offset_x = screen_x + (screen_width - region_width) // 2

        outer_thickness = math.ceil(screen_width * outer_percent / 100)
        inner_thickness = max(math.ceil(screen_width * inner_percent / 100), 1)

        # outer
        _draw_border(display, region_offset_x, screen_y, region_width, screen_height, outer_thickness, 0x000000)

        # inner
        _draw_border(
            display,
            region_offset_x + outer_thickness,
            screen_y + outer_thickness,
            region_width - 2 * outer_thickness,
            screen_height - 2 * outer_thickness,
            inner_thickness,
            _BORDER_COLOR_VALUES.get(border_color, 0xFFFFFF),
        )


def _main() -> None:
    import signal
    import sys

    border_size = 'medium'
    border_color = 'white'
    border_ratio = None

    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] in ('-s', '--size') and i + 1 < len(args):
            border_size = args[i + 1]
            i += 2
        elif args[i] in ('-c', '--color') and i + 1 < len(args):
            border_color = args[i + 1]
            i += 2
        elif args[i] in ('-r', '--ratio') and i + 1 < len(args):
            border_ratio = args[i + 1]
            i += 2
        else:
            i += 1

    draw_gun_borders(get_gun_border_dimensions(border_size), border_color, border_ratio)

    while True:
        signal.pause()


if __name__ == '__main__':
    _main()
