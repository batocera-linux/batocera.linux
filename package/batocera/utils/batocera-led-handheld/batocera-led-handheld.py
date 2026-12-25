#!/usr/bin/env python3

"""
LED Service Daemon for handheld devices
Show battery level and retroachievements through LED controllers
Written for Batocera - @lbrpdx & @dmanlfc

In order to configure your own color mapping
edit a file /userdata/system/configs/leds.conf with:

Battery in %
Color in RGB syntax
Each line is: battery_threshold=rgb_color
default is:

  3=PULSE
  5=FF0000
  10=CC3333
  15=ESCOLOR
  100=009900

100 is when a charger is plugged in
You can use PULSE, RAINBOW, CHROMA and OFF as rgb_color for special effects.

ESCOLOR is the default one set with sliders in EmulationStation
PULSE_RRGGBB and BLINK_RRGGBB pulse or blink a given color.

With the BATTERY led mode in EmulationStation, the leds show the battery level.
Its levels are set in EmulationStation, or in batocera.conf, default is:

  led.battery.levels=0:BLINK_FF0000,5:FF0000,20:FF5000,40:FFC800,60:00FF00
  led.battery.charging=PULSE
  led.battery.full=BLINK_00FF00

charging and full are used while a charger is plugged in:
PULSE pulses the color of the current level, LEVEL shows it as is.

Also, if you want to trigger a fancy rainbow effect when you unlock a retroachievement,
SSH into Batocera and type the 3 commands:

   mkdir -p /userdata/system/configs/emulationstation/scripts/achievements/
   echo "/usr/bin/batocera-led-handheld rainbow" > /userdata/system/configs/emulationstation/scripts/achievements/leds.sh
   chmod +x /userdata/system/configs/emulationstation/scripts/achievements/leds.sh

"""
from __future__ import annotations

import os
import sys
import time
from threading import Thread
from typing import TYPE_CHECKING

import batoled

from batocera_common.paths import CONFIGS

if TYPE_CHECKING:
    from pathlib import Path

DEBUG = 0
CHECK_INTERVAL  = 3  # seconds between two checks
LED_CHANGE_TIME = 120 # seconds to prevent changes while entering the settings menu
CONFIG_FILE = CONFIGS / 'leds.conf'
BLOCK_FILE='/var/run/led-handheld-block'
BATTERY_LEVELS = "0:BLINK_FF0000,5:FF0000,20:FF5000,40:FFC800,60:00FF00"

def check_support():
    model = batoled.batocera_model()
    if model in ["pwm", "rgbaddr", "legiongos", "legiongo", "multiled", "dual_multiled", "odin_mono", "cubexx", "rg_vita_pro", "r36ultra", "rg55g1"]:
        for path in [
            "/sys/class/power_supply/BAT0", 
            "/sys/class/power_supply/BAT1", 
            "/sys/class/power_supply/qcom-battery", 
            "/sys/class/power_supply/battery"
        ]:
            if os.path.exists(path):
                return path
    if model in ["rgb"]:
        path = "/sys/class/power_supply/BAT0/"
        if os.path.exists(path):
            return path
    else:
        print("Device unsupported.")
        return None

# Read color from the config file
def read_color(tempval, configlist):
    for curconfig in configlist:
        curpair = curconfig.split("=")
        tempcfg = int(curpair[0])
        fancfg = curpair[1]
        if int(tempval) >= tempcfg:
            return fancfg
    return 0

# Load the config file to memory
def load_config(fname: Path) -> list[str]:
    newconfig: list[str] = []
    try:
        with fname.open() as fp:
            for curline in fp:
                if not curline:
                    continue
                tmpline = curline.strip()
                if not tmpline:
                    continue
                if tmpline[0] == "#":
                    continue
                tmppair = tmpline.split("=")
                if len(tmppair) != 2:
                    continue
                tempval = 0
                fanval = 0
                try:
                    tempval = int(tmppair[0])
                    if tempval < 0 or tempval > 100:
                        continue
                except:
                    continue
                try:
                    fanval = tmppair[1]
                except:
                    continue
                newconfig.append(f'{tempval:3.0f}={fanval}')
        if len(newconfig) > 0:
            newconfig.sort(reverse=True)
    except:
        return []
    return newconfig

# Battery led mode levels as battery_threshold=rgb_color, highest first, then the charging and full colors
def battery_config() -> tuple[list[str], str, str]:
    levels: list[str] = []
    for value in [batoled.batoconf("led.battery.levels") or "", BATTERY_LEVELS]:
        for item in value.split(","):
            level, _, color = item.strip().partition(":")
            if level.isdigit() and int(level) <= 100 and color:
                levels.append(f'{int(level):3.0f}={color}')
        if levels:
            break
    levels.sort(reverse=True)
    return levels, batoled.batoconf("led.battery.charging") or "PULSE", batoled.batoconf("led.battery.full") or "BLINK_00FF00"

# Color of the current battery level, or the charging one while plugged in
def battery_action(level, status, batteryconfig):
    levels, charging, full = batteryconfig
    action = read_color(level, levels) or "OFF"
    if status == "Full" or (status == "Charging" and level >= 100):
        plugged = full
    elif status == "Charging":
        plugged = charging
    else:
        return action
    if plugged == "LEVEL":
        return action
    if plugged == "PULSE":
        color = action.split("_")[-1]
        return f"PULSE_{color}" if len(color) == 6 else action
    return plugged

# Check the current battery level and adjust led color
def led_check(led):
    ledconfig = ["100=009900", "15=ESCOLOR", "10=CC3333", "5=FF0000", "3=PULSE"] # Default values when no config file
    tmpconfig = load_config(CONFIG_FILE)
    if len(tmpconfig) > 0:
        ledconfig = tmpconfig
    if (DEBUG):
        print(ledconfig)
    last_state = None
    last_brightness = batoled.batoconf("led.brightness")
    while True:
        try:
            if batoled.batoconf("led.enabled") == "0":
                if color_changes_allowed():
                    led.set_color("000000") # Ensure the LED is physically off
                time.sleep(CHECK_INTERVAL)
                continue
        except Exception:
            pass

        try:
            with open(PATH + '/capacity', 'r') as tp, \
                    open(PATH + '/status','r') as st:
                bt = tp.readline().strip()
                ch = st.readline().strip()
                mode = batoled.batoconf("led.mode") or "static"
                brightness = batoled.batoconf("led.brightness")
                if brightness != last_brightness:
                    last_brightness = brightness
                    last_state = None
                if mode == "battery":
                    block = battery_action(int(bt), ch, battery_config())
                else:
                    if (ch == "Charging") or (ch == "Full"):
                        bt = '100'
                    if (ch == "Discharging") and (bt == "100"):
                        bt = '99'
                    block = read_color(bt, ledconfig)
                
                # Resolve the color block or transition mode dynamically
                target_action = block
                if block == "ESCOLOR":
                    if mode == "rainbow":
                        target_action = "RAINBOW"
                    elif mode == "chroma":
                        target_action = "CHROMA"
                    elif mode == "pulse":
                        target_action = "PULSE"

                # PULSE_RRGGBB and BLINK_RRGGBB: draw frames until the next check, without reading the battery each frame
                if batoled.getEffectRGB(target_action) is not None:
                    end = time.time() + CHECK_INTERVAL
                    last_frame = None
                    while time.time() < end:
                        frame = batoled.getEffectRGB(target_action)
                        if frame != last_frame and color_changes_allowed():
                            led.set_color(frame)
                            last_frame = frame
                        time.sleep(0.1)
                    last_state = target_action
                    continue

                # Check if this is a software-driven effect that requires continuous looping
                is_software_effect = target_action in ["RAINBOW", "CHROMA", "PULSE"] and batoled.batocera_model() in ["pwm", "rgb", "rgbaddr", "multiled", "dual_multiled", "odin_mono", "rg55g1"]

                # Only write to the hardware if the state has changed, or if it is a software effect that needs looping
                # a one-shot effect ends on ESCOLOR, the battery mode puts its color back
                if target_action != last_state or is_software_effect or (mode == "battery" and len(target_action) == 6 and led.get_color() != target_action.upper()):
                    try:
                        if DEBUG:
                            print(f"Set color to {target_action} for {bt}%")
                        if color_changes_allowed():
                            led.set_color(target_action)
                            last_state = target_action
                    except Exception as e:
                        print (f"Error: {e}") 

                if is_software_effect:
                    time.sleep(0.1)
                else:
                    time.sleep(CHECK_INTERVAL)
        except Exception as e:
            print(f"Error reading battery status: {e}")
            time.sleep(CHECK_INTERVAL)

# Prevent color changes when entering color selection
def block_color_changes(block):
    with open(BLOCK_FILE, "w+") as fp:
        if block:
            fp.write(str(time.time()))
        else:
            fp.write("0")

def color_changes_allowed():
    try:
        with open(BLOCK_FILE, "r") as fp:
            line = fp.read().strip()
            diff = time.time() - float(line)
            if diff < LED_CHANGE_TIME:
                return (False)
        if line != "0":
            with open(BLOCK_FILE, "w+") as fp:
                fp.write("0")
        return (True)
    except:
        return (True)

# argument: start, stop, or no argument = show battery %
PATH = check_support()
if PATH is None:
    exit()
if len(sys.argv) > 1:
    led = batoled.led()
    if sys.argv[1] == "start":
        try:
            led.set_brightness_conf()
            t = Thread(target=led_check, args=(led,))
            t.start()
        except Exception as e:
            print (f"Could not launch daemon: {e}")
            t.stop()
    elif sys.argv[1] in ["stop", "off"]:
        led.turn_off()
    elif sys.argv[1] in ["retroachievement", "rainbow"]:
        if color_changes_allowed():
            block_color_changes(True)
            batoled.forced_effect = True
            try:
                led.rainbow_effect()
            finally:
                block_color_changes(False)
    elif sys.argv[1] == "chroma":
        if color_changes_allowed():
            block_color_changes(True)
            batoled.forced_effect = True
            try:
                led.chroma_effect()
            finally:
                block_color_changes(False)
    elif sys.argv[1] == "pulse":
        if color_changes_allowed():
            block_color_changes(True)
            batoled.forced_effect = True
            try:
                led.pulse_effect()
            finally:
                block_color_changes(False)
    elif sys.argv[1] == "set_color" and len(sys.argv) > 2:
        if color_changes_allowed():
            led.set_color(sys.argv[2])
    elif sys.argv[1] == "get_color":
        print(led.get_color())
    elif sys.argv[1] == "battery_profile":
        (levels, charging, full) = battery_config()
        for level in reversed(levels):
            print(level.strip())
        print(f'charging={charging}')
        print(f'full={full}')
    elif sys.argv[1] == "set_color_dec" and len(sys.argv) > 2:
        if color_changes_allowed():
            rgb = " ".join(sys.argv[2:]) + " "
            led.set_color_dec(rgb)
    elif sys.argv[1] == "set_color_force_dec" and len(sys.argv) > 2:
        rgb = " ".join(sys.argv[2:]) + " "
        led.set_color_dec(rgb)
    elif sys.argv[1] == "get_color_dec":
        print(led.get_color_dec())
    elif sys.argv[1] == "block_color_changes":
        block_color_changes(True)
    elif sys.argv[1] == "unblock_color_changes":
        block_color_changes(False)
    elif sys.argv[1] == "set_brightness" and len(sys.argv) > 2:
        led.set_brightness(sys.argv[2])
    elif sys.argv[1] == "get_brightness":
        (b, m) = led.get_brightness()
        print(f'{b} {m}')
else:
    with open(PATH + '/capacity', 'r') as tp, \
            open(PATH + '/status','r') as st:
        bt = tp.readline().strip()
        ch = st.readline().strip()
        print (f"Battery: {bt}% ({ch})")
