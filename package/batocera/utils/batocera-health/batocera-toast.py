#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import sys

import gi

if not os.environ.get('WAYLAND_DISPLAY'):
    os.environ['GDK_BACKEND'] = 'x11'
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk  # noqa: E402

_COLORS = {'info': '#2f6fdf', 'warning': '#e0a000', 'critical': '#d93636'}


def _css(level: str) -> bytes:
    color = _COLORS.get(level, _COLORS['info'])
    return f"""
    window {{ background-color: rgba(0, 0, 0, 0); }}
    .toast {{
        background-color: rgba(20, 20, 24, 0.92);
        border-left: 6px solid {color};
        border-radius: 10px;
        padding: 14px 18px;
    }}
    .title {{ color: #ffffff; font-weight: bold; font-size: 20px; }}
    .message {{ color: #d8d8d8; font-size: 16px; }}
    """.encode()


def build(title: str, message: str, level: str) -> Gtk.Window:
    wayland = bool(os.environ.get('WAYLAND_DISPLAY'))
    window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL if wayland else Gtk.WindowType.POPUP)
    window.set_decorated(False)
    window.set_accept_focus(False)
    window.set_app_paintable(True)
    if (screen := window.get_screen()) and (visual := screen.get_rgba_visual()):
        window.set_visual(visual)

    provider = Gtk.CssProvider()
    provider.load_from_data(_css(level))
    Gtk.StyleContext.add_provider_for_screen(window.get_screen(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def label(text: str, cls: str) -> Gtk.Label:
        widget = Gtk.Label(label=text, xalign=0)
        widget.get_style_context().add_class(cls)
        return widget

    text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    text.pack_start(label(title, 'title'), False, False, 0)
    if message:
        body = label(message, 'message')
        body.set_line_wrap(True)
        body.set_max_width_chars(42)
        text.pack_start(body, False, False, 0)
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    box.get_style_context().add_class('toast')
    box.pack_start(text, True, True, 0)
    window.add(box)

    if wayland:
        gi.require_version('GtkLayerShell', '0.1')
        from gi.repository import GtkLayerShell

        GtkLayerShell.init_for_window(window)
        GtkLayerShell.set_namespace(window, 'batocera-toast')
        GtkLayerShell.set_layer(window, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(window, GtkLayerShell.KeyboardMode.NONE)
        for edge, margin in ((GtkLayerShell.Edge.TOP, 24), (GtkLayerShell.Edge.RIGHT, 24)):
            GtkLayerShell.set_anchor(window, edge, True)
            GtkLayerShell.set_margin(window, edge, margin)
    else:
        window.set_keep_above(True)
        window.connect('realize', _place_top_right)
    return window


def _place_top_right(window: Gtk.Window) -> None:
    display = window.get_display()
    monitor = display.get_primary_monitor() or display.get_monitor(0)
    if monitor is None:
        return
    geometry = monitor.get_geometry()
    width, _ = window.get_size()
    window.move(geometry.x + geometry.width - width - 24, geometry.y + 24)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Pop-up shown above the running game.')
    parser.add_argument('--level', choices=tuple(_COLORS), default='info')
    parser.add_argument('--seconds', type=float, default=6)
    parser.add_argument('title')
    parser.add_argument('message', nargs='?', default='')
    args = parser.parse_args(argv)

    if not Gtk.init_check()[0]:
        print('batocera-toast: no display', file=sys.stderr)
        return 1
    window = build(args.title, args.message, args.level)
    window.connect('destroy', Gtk.main_quit)
    window.show_all()
    if not os.environ.get('WAYLAND_DISPLAY'):
        _place_top_right(window)
    GLib.timeout_add(int(args.seconds * 1000), window.destroy)
    Gtk.main()
    return 0


if __name__ == '__main__':
    sys.exit(main())
