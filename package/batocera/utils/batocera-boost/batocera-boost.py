#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

DOLPHIN = {
    'gfxbackend': ('Vulkan', 'Vulkan'),
    'internal_resolution': (3, 2),
    'ubershaders': (2, None),
    'anisotropic_filtering': (4, 2),
}
# system -> key -> value for (high, mid); None keeps Batocera's default. Low-end GPUs get nothing.
PRESETS: dict[str, dict[str, tuple]] = {
    'global': {'powermode': ('highperformance', 'highperformance')},
    'ps2': {'pcsx2_gfxbackend': (14, 14), 'pcsx2_resolution': (3, 2), 'pcsx2_anisotropic_filtering': (16, 8)},
    'gamecube': DOLPHIN,
    'wii': DOLPHIN,
    'wiiu': {'cemu_gfxbackend': (1, 1), 'cemu_async': (True, True)},
    'ps3': {
        'rpcs3_gfxbackend': ('Vulkan', 'Vulkan'),
        'rpcs3_resolution_scale': (150, 100),
        'rpcs3_anisotropic': (16, 8),
    },
    'psp': {'gfxbackend': ('VULKAN', 'VULKAN'), 'internal_resolution': (4, 3), 'anisotropic_filtering': (4, 3)},
    'psvita': {'vita3k_gfxbackend': ('Vulkan', 'Vulkan'), 'vita3k_resolution': (2, 1.5)},
    '3ds': {
        'azahar_graphics_api': (2, 2),
        'azahar_resolution_factor': (5, 4),
        'azahar_use_hw_shader': (1, 1),
        'azahar_async_shader_compilation': (1, 1),
    },
    'xbox': {'xemu_api': ('VULKAN', 'VULKAN'), 'xemu_render': (2, 2)},
    'dreamcast': {'reicast_internal_resolution': ('1920x1440', '1280x960')},
    'psx': {'swanstation_resolution_scale': (5, 4), 'swanstation_pgxp': ('true', 'true')},
}
TIERS = ('high', 'mid', 'low')
LINE = re.compile(r'^\s*([^#=\s][^=]*?)\s*=(.*)$')
MARK = '# batocera-boost'
USERDATA = Path('/userdata')
CONF = USERDATA / 'system/batocera.conf'
STATE = USERDATA / 'system/configs/batocera-boost/state.json'


def detect_vram_mib() -> int:
    sizes = [0]
    # discrete GPUs' device-local memory, from Vulkan (works for NVIDIA without nvidia-smi)
    try:
        out = subprocess.run(['vulkaninfo'], capture_output=True, text=True, timeout=20).stdout
    except OSError, subprocess.SubprocessError:
        out = ''
    discrete, heap = False, 0
    for line in out.splitlines():
        if 'deviceType' in line:
            discrete = 'DISCRETE_GPU' in line
        elif m := re.match(r'\s*size\s*=\s*(\d+)', line):
            heap = int(m[1])
        elif discrete and 'MEMORY_HEAP_DEVICE_LOCAL_BIT' in line:
            sizes.append(heap >> 20)
    for f in Path('/sys/class/drm').glob('card*/device/mem_info_vram_total'):
        try:
            sizes.append(int(f.read_text()) >> 20)
        except OSError, ValueError:
            pass
    return max(sizes)


def tier_for(vram_mib: int) -> str:
    return 'high' if vram_mib >= 5500 else 'mid' if vram_mib >= 3500 else 'low'


def read_lines(conf: Path) -> list[str]:
    return conf.read_text(encoding='utf-8', errors='surrogateescape').splitlines() if conf.is_file() else []


def read_settings(conf: Path) -> dict[str, str]:
    return {m[1]: m[2].strip() for line in read_lines(conf) if (m := LINE.match(line))}


def plan(conf: Path, tier: str, hud: bool) -> tuple[dict[str, str], list[str]]:
    wanted = {}
    if tier != 'low':
        i = TIERS.index(tier)
        wanted = {f'{s}.{k}': str(v[i]) for s, keys in PRESETS.items() for k, v in keys.items() if v[i] is not None}
    if hud:
        wanted['global.hud'] = 'perf'
    current = read_settings(conf)
    changes = {k: v for k, v in wanted.items() if k not in current}
    notes = [f'Kept your setting {k}={current[k]}.' for k, v in wanted.items() if current.get(k, v) != v]
    return changes, notes


def write_conf(conf: Path, text: str) -> None:
    tmp = conf.with_name(conf.name + '.boost-tmp')
    tmp.write_text(text, encoding='utf-8', errors='surrogateescape')
    if conf.exists():
        shutil.copystat(conf, tmp)
    tmp.replace(conf)


def apply(conf: Path, state: Path, tier: str, hud: bool, dry_run: bool) -> list[str]:
    changes, notes = plan(conf, tier, hud)
    out = [f'batocera-boost: {tier} GPU, {"would set" if dry_run else "set"} {len(changes)} settings']
    out += [f'  {k}={v}' for k, v in sorted(changes.items())] + notes
    if dry_run or not changes:
        return out
    text = conf.read_text(encoding='utf-8', errors='surrogateescape') if conf.exists() else ''
    if text:
        shutil.copy2(conf, conf.with_name(f'{conf.name}.before-boost-{time.strftime("%Y%m%d-%H%M%S")}'))
    done = json.loads(state.read_text()) if state.is_file() else {}
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps(done | changes, indent=2))  # first, so an interrupted run can be undone
    lines = ''.join(f'{k}={v}\n' for k, v in sorted(changes.items()))
    write_conf(conf, text.rstrip('\n') + f'\n\n{MARK}\n{lines}')
    out.append('Used from the next game launch.')
    return out


def undo(conf: Path, state: Path) -> list[str]:
    if not state.is_file():
        return ['batocera-boost: nothing to undo.']
    done = json.loads(state.read_text())
    kept, removed = [], 0
    for line in read_lines(conf):
        m = LINE.match(line)
        if m and done.get(m[1]) == m[2].strip():
            removed += 1
        elif line != MARK:
            kept.append(line)
    write_conf(conf, '\n'.join(kept).rstrip('\n') + '\n')
    state.unlink()
    return [f'batocera-boost: removed {removed} settings.']


def popup(message: str) -> None:
    try:
        urllib.request.urlopen('http://127.0.0.1:1234/messagebox', data=message.encode(), timeout=3).close()
    except OSError:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Graphics presets matched to the GPU.')
    parser.add_argument('command', choices=('apply', 'undo', 'status'))
    parser.add_argument('--tier', choices=TIERS, help='skip GPU detection')
    parser.add_argument('--hud', action='store_true', help='also show the FPS overlay')
    parser.add_argument('--popup', action='store_true', help='show the result in EmulationStation')
    args = parser.parse_args(argv)
    try:
        if args.command == 'undo':
            lines = undo(CONF, STATE)
        else:
            tier = args.tier or tier_for(detect_vram_mib())
            lines = apply(CONF, STATE, tier, args.hud, args.command == 'status')
    except (OSError, ValueError) as error:
        lines = [f'batocera-boost failed: {error}']
    print('\n'.join(lines))
    if args.popup:
        popup(f'{lines[0]}. {lines[-1]}' if len(lines) > 1 else lines[0])
    return 1 if 'failed' in lines[0] else 0


if __name__ == '__main__':
    sys.exit(main())
