#!/usr/bin/env python3
#
# This file is part of the batocera distribution (https://batocera.org).
# Copyright (c) 2026+.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, version 3.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.
#
# YOU MUST KEEP THIS HEADER AS IT IS
#
# Usage: batocera-record-indicator PID_FILE
#
# Shows a breathing red dot in the top right corner of the primary screen while
# the recorders listed in PID_FILE run. It goes away with the last recorder, or
# as soon as batocera-record removes or rewrites the file.
from __future__ import annotations

import json
import math
import os
import signal
import subprocess
import sys
from pathlib import Path

os.environ.setdefault('NO_AT_BRIDGE', '1')

import cairo
import gi

gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk

WAYLAND = os.environ.get('GDK_BACKEND') == 'wayland'
if WAYLAND:
    gi.require_version('GtkLayerShell', '0.1')
    from gi.repository import GtkLayerShell

TICK_MS = 100
PERIOD_TICKS = 24


def read_pids(pid_file):
    try:
        return [int(pid) for pid in pid_file.read_text().split()]
    except (OSError, ValueError):
        return []


def is_alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def primary_monitor(display):
    if not WAYLAND:
        return display.get_primary_monitor() or display.get_monitor(0)

    # GTK3 has no output names on Wayland, so match the position in the layout
    try:
        name = subprocess.check_output(['batocera-resolution', 'currentOutput'], text=True, timeout=3).strip()
        outputs = json.loads(subprocess.check_output(['wlr-randr', '--json'], timeout=3))
    except (OSError, subprocess.SubprocessError, ValueError):
        outputs = []
    for output in outputs:
        if output['name'] == name and output['enabled']:
            return display.get_monitor_at_point(output['position']['x'], output['position']['y'])
    return display.get_monitor(0)


class Indicator(Gtk.Window):
    def __init__(self, pid_file):
        # An override-redirect window stays above fullscreen games on X11
        super().__init__(type=Gtk.WindowType.TOPLEVEL if WAYLAND else Gtk.WindowType.POPUP)
        self.pid_file = pid_file
        self.pids = read_pids(pid_file)
        self.tick = 0
        self.set_title('Batocera recording indicator')
        self.set_app_paintable(True)
        self.set_accept_focus(False)
        if visual := self.get_screen().get_rgba_visual():
            self.set_visual(visual)

        if WAYLAND:
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
            GtkLayerShell.set_exclusive_zone(self, -1)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)

        self.connect('draw', self.on_draw)
        self.connect('destroy', Gtk.main_quit)
        # GTK sets its own input region while mapping, so ours has to come after
        self.connect('map', lambda _window: GLib.idle_add(self.apply_shape))
        self.get_screen().connect('monitors-changed', lambda _screen: self.place())
        self.place()
        self.show_all()
        GLib.timeout_add(TICK_MS, self.on_tick)

    def place(self):
        monitor = primary_monitor(Gdk.Display.get_default())
        area = monitor.get_geometry()
        self.size = max(10, min(area.width, area.height) // 36)
        self.set_size_request(self.size, self.size)
        self.resize(self.size, self.size)
        if WAYLAND:
            GtkLayerShell.set_monitor(self, monitor)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, self.size)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, self.size)
        else:
            self.move(area.x + area.width - 2 * self.size, area.y + self.size)
        if self.get_mapped():
            self.apply_shape()

    def apply_shape(self):
        window = self.get_window()
        # Clicks and touches go through to the game
        window.input_shape_combine_region(cairo.Region(), 0, 0)
        if not self.get_screen().is_composited():
            # No transparency without a compositor: cut the window to a disc
            mask = cairo.ImageSurface(cairo.FORMAT_A1, self.size, self.size)
            self.draw_disc(cairo.Context(mask))
            window.shape_combine_region(Gdk.cairo_region_create_from_surface(mask), 0, 0)
        return False

    def draw_disc(self, context):
        radius = self.size / 2
        context.arc(radius, radius, radius, 0, 2 * math.pi)
        context.fill()

    def on_draw(self, _widget, context):
        level = 0.7 + 0.3 * math.cos(2 * math.pi * self.tick / PERIOD_TICKS)
        context.set_operator(cairo.OPERATOR_SOURCE)
        if self.get_screen().is_composited():
            context.set_source_rgba(0, 0, 0, 0)
            context.paint()
            context.set_source_rgba(1, 0, 0, level)
        else:
            context.set_source_rgb(level, 0, 0)
        self.draw_disc(context)
        return True

    def on_tick(self):
        if read_pids(self.pid_file) != self.pids or not any(map(is_alive, self.pids)):
            Gtk.main_quit()
            return False
        self.tick = (self.tick + 1) % PERIOD_TICKS
        self.queue_draw()
        return True


def main():
    if len(sys.argv) != 2:
        sys.exit('Usage: batocera-record-indicator PID_FILE')

    signal.signal(signal.SIGINT, signal.SIG_DFL)
    if not Gtk.init_check()[0]:
        sys.exit('batocera-record-indicator: no display')
    Indicator(Path(sys.argv[1]))
    Gtk.main()


if __name__ == '__main__':
    main()
