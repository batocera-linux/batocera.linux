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

import json
import logging
import subprocess
import sys
from typing import ClassVar

import gi

from batocera_bezel_overlay.overlay import Overlay

try:
    gi.require_version('Gtk', '3.0')
    gi.require_foreign('cairo')

    import cairo
    from gi.repository import Gdk, GLib, Gtk
except (ImportError, ValueError) as exc:
    print('Error: Dependencies not met.', exc)
    sys.exit(1)

_log = logging.getLogger(__name__)


def _primary_monitor() -> Gdk.Monitor | None:
    # a layer surface without a monitor lands on the output that last had input, so pin it to the
    # primary output; GTK3 has no output names on Wayland, so match its layout position instead
    try:
        name = subprocess.run(
            ['batocera-resolution', 'currentOutput'], capture_output=True, text=True, timeout=3, check=True
        ).stdout.strip()
        outputs = json.loads(
            subprocess.run(['wlr-randr', '--json'], capture_output=True, text=True, timeout=3, check=True).stdout
        )
    except OSError, subprocess.SubprocessError, ValueError:
        _log.exception('Could not look up the primary output')
        return None

    position = next(
        ((output['position']['x'], output['position']['y']) for output in outputs if output.get('name') == name),
        None,
    )
    if position is None or (display := Gdk.Display.get_default()) is None:
        return None

    for index in range(display.get_n_monitors()):
        monitor = display.get_monitor(index)
        if monitor is not None and (monitor.get_geometry().x, monitor.get_geometry().y) == position:
            return monitor

    return None


class WaylandOverlay(Overlay):
    """Specialized Overlay for Wayland environments using GtkLayerShell."""

    __gtype_name__ = 'WaylandOverlay'

    window_type: ClassVar[Gtk.WindowType] = Gtk.WindowType.TOPLEVEL

    def _apply_input_passthrough(self) -> bool:
        """Make the mapped layer surface ignore pointer and touch input."""
        try:
            gdk_window = self.get_window()
            if gdk_window is None:
                _log.error('Wayland input pass-through: no Gdk.Window available')
                return False

            region = cairo.Region()
            gdk_window.input_shape_combine_region(region, 0, 0)
            gdk_window.invalidate_rect(None, False)

            _log.debug('Wayland input pass-through configured successfully.')
        except Exception:
            _log.exception('Failed to configure Wayland input pass-through')

        # GLib.idle_add expects False to remove the callback.
        return False

    def do_map(self) -> None:
        Gtk.Window.do_map(self)

        # GtkLayerShell configures the wl_surface during mapping. Applying the
        # empty input region afterwards prevents it from being overwritten.
        GLib.idle_add(self._apply_input_passthrough)

    def setup(self, dimensions: tuple[int, int], /) -> None:
        """Bind window overlay parameters using GtkLayerShell on Wayland."""

        try:
            from batocera_bezel_overlay.layer_shell import GtkLayerShell

            _log.debug('Initializing Wayland Layer Shell layers...')

            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)

            if (monitor := _primary_monitor()) is not None:
                GtkLayerShell.set_monitor(self, monitor)

            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)

            # Stretch overlay across physical screen edges
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.BOTTOM, True)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)

        except ValueError, ImportError:
            _log.exception(
                'Wayland GtkLayerShell initialization failed. Falling back to standard positioning.',
            )
            self.resize(*dimensions)
