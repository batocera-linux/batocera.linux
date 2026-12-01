#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

ES_API = 'http://localhost:1234'
REPORT = Path(os.environ.get('BATOCERA_HEALTH_REPORT', '/userdata/system/logs/health-report.txt'))
LOG_FILE = Path(os.environ.get('BATOCERA_HEALTH_LOG', '/userdata/system/logs/health.log'))
USERDATA = Path('/userdata')
CPU_SENSORS = ('k10temp', 'coretemp', 'zenpower')
GPU_SENSORS = ('amdgpu', 'nouveau', 'i915', 'xe')
PCI_VENDORS = {'10de': 'NVIDIA', '1002': 'AMD', '8086': 'Intel'}
KERNEL_ERRORS = re.compile(
    r'NVRM: .*(fail|error|not supported)|GPU has fallen off the bus|amdgpu.*(ring \S+ timeout|failed|hang)'
    r'|i915.*(GPU HANG|failed)|firmware: failed to load|Direct firmware load for \S+ failed',
    re.I,
)
COOLING = 'it is slowing down. Check the fans and vents.'

_logger = logging.getLogger('health')


@dataclass(frozen=True)
class Alert:
    key: str
    level: str
    title: str
    message: str


def read(path: Path) -> str | None:
    try:
        return path.read_text().strip()
    except OSError:
        return None


def run(cmd: list[str], timeout: float) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except OSError, subprocess.SubprocessError:
        return ''


def parse_psi(text: str | None) -> dict[str, float]:
    return {
        line.split()[0]: float(m[1]) for line in (text or '').splitlines() if (m := re.search(r'avg10=([\d.]+)', line))
    }


def check_storage(path: Path = USERDATA) -> list[Alert]:
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return []
    free_gb = usage.free / 1e9
    if free_gb < 1:
        return [Alert('storage', 'critical', 'Storage almost full', f'Only {free_gb:.1f} GB free. Saves may fail.')]
    if free_gb < 5 or (usage.total and usage.free / usage.total < 0.03):
        return [Alert('storage', 'warning', 'Low storage', f'{free_gb:.1f} GB free on your games drive.')]
    return []


def check_pressure(proc: Path = Path('/proc'), *, in_game: bool) -> list[Alert]:
    io, mem, cpu = (parse_psi(read(proc / 'pressure' / k)) for k in ('io', 'memory', 'cpu'))
    meminfo = {m[1]: int(m[2]) for m in re.finditer(r'(\w+):\s+(\d+)', read(proc / 'meminfo') or '')}
    total, available = meminfo.get('MemTotal', 0), meminfo.get('MemAvailable', 0)
    alerts = []
    if in_game and io.get('full', 0) >= 25:
        alerts.append(
            Alert('io', 'warning', 'Storage too slow', 'The game is waiting for the disk: expect loading stutter.')
        )
    if (total and available / total < 0.05) or mem.get('full', 0) >= 10:
        alerts.append(
            Alert('memory', 'warning', 'Low memory', 'RAM is almost full: close other apps or lower settings.')
        )
    if in_game and cpu.get('some', 0) >= 80:
        alerts.append(
            Alert('cpu', 'info', 'CPU overloaded', 'The processor is the bottleneck: lower emulator settings.')
        )
    return alerts


def read_temperatures(hwmon: Path = Path('/sys/class/hwmon')) -> dict[str, float]:
    temps: dict[str, float] = {}
    for sensor in hwmon.glob('hwmon*'):
        if name := read(sensor / 'name'):
            for t in sensor.glob('temp*_input'):
                if (value := read(t)) and value.lstrip('-').isdigit():
                    temps[name] = max(temps.get(name, -273.0), int(value) / 1000)
    return temps


def check_temperatures(temps: dict[str, float]) -> list[Alert]:
    cpu = max((v for k, v in temps.items() if k in CPU_SENSORS), default=None)
    gpu = max((v for k, v in temps.items() if k in GPU_SENSORS), default=None)
    alerts = []
    if cpu is not None and cpu >= 95:
        alerts.append(Alert('cpu-temp', 'warning', 'CPU overheating', f'{cpu:.0f}°C: {COOLING}'))
    if gpu is not None and gpu >= 90:
        alerts.append(Alert('gpu-temp', 'warning', 'GPU overheating', f'{gpu:.0f}°C: {COOLING}'))
    return alerts


def process_tree(root_names: tuple[str, ...] = ('batocera-launch',), proc: Path = Path('/proc')) -> list[int]:
    children: dict[int, list[int]] = {}
    todo = []
    for p in proc.glob('[0-9]*'):
        try:
            ppid = int((read(p / 'stat') or '').rsplit(')', 1)[1].split()[1])
        except IndexError, ValueError:
            continue
        children.setdefault(ppid, []).append(int(p.name))
        if any(name in (read(p / 'cmdline') or '').replace('\x00', ' ') for name in root_names):
            todo.append(int(p.name))
    tree = []
    while todo:
        kids = children.get(todo.pop(), [])
        tree += kids
        todo += kids
    return tree


def proc_state_and_ticks(pid: int, proc: Path = Path('/proc')) -> tuple[str, int] | None:
    try:
        fields = (read(proc / str(pid) / 'stat') or '').rsplit(')', 1)[1].split()
        return fields[0], int(fields[11]) + int(fields[12])
    except IndexError, ValueError:
        return None


@dataclass
class FreezeDetector:
    idle_seconds: float = 30
    disk_wait_seconds: float = 15
    _last_ticks: int | None = None
    _idle_since: float | None = None
    _wait_since: float | None = None

    def update(self, samples: list[tuple[str, int]], now: float) -> Alert | None:
        if not samples:
            self._last_ticks = self._idle_since = self._wait_since = None
            return None
        ticks = sum(t for _, t in samples)
        idle = self._last_ticks is not None and ticks - self._last_ticks <= 1
        self._idle_since = (now if self._idle_since is None else self._idle_since) if idle else None
        self._last_ticks = ticks
        waiting = any(state == 'D' for state, _ in samples)
        self._wait_since = (now if self._wait_since is None else self._wait_since) if waiting else None

        if self._wait_since is not None and now - self._wait_since >= self.disk_wait_seconds:
            msg = 'Waiting for the disk. If it does not recover, press HOTKEY + START.'
            return Alert('hang-io', 'critical', 'Game stuck on storage', msg)
        if self._idle_since is not None and now - self._idle_since >= self.idle_seconds:
            msg = 'Press HOTKEY + START to quit it.'
            return Alert('hang', 'critical', 'Game not responding', msg)
        return None


@dataclass
class Gpu:
    pci: str
    vendor: str
    driver: str | None
    cards: list[str] = field(default_factory=list)
    connected: list[str] = field(default_factory=list)


def find_gpus(sys_root: Path = Path('/sys')) -> list[Gpu]:
    gpus: dict[str, Gpu] = {}
    for dev in (sys_root / 'bus/pci/devices').glob('*'):
        if not (read(dev / 'class') or '').startswith('0x03'):
            continue
        vendor = (read(dev / 'vendor') or '').removeprefix('0x')
        driver = (dev / 'driver').readlink().name if (dev / 'driver').is_symlink() else None
        gpus[dev.name] = Gpu(dev.name, PCI_VENDORS.get(vendor, vendor), driver)
    for card in (sys_root / 'class/drm').glob('card[0-9]*'):
        if '-' in card.name or not (card / 'device').exists():
            continue
        if gpu := gpus.get(Path(os.path.realpath(card / 'device')).name):
            gpu.cards.append(card.name)
            for status in (sys_root / 'class/drm').glob(f'{card.name}-*/status'):
                if read(status) == 'connected':
                    gpu.connected.append(status.parent.name.split('-', 1)[1])
    return sorted(gpus.values(), key=lambda g: g.pci)


def diagnose_gpus(
    gpus: list[Gpu], *, module_params: dict[str, str], vulkan_devices: list[str], kernel_log: str
) -> list[Alert]:
    alerts: list[Alert] = []
    for gpu in gpus:
        nvidia = gpu.vendor == 'NVIDIA'
        if gpu.driver is None:
            msg = 'This GPU is unused (black screen on its outputs). See the health report.'
            alerts.append(Alert(f'nodriver-{gpu.pci}', 'critical', f'{gpu.vendor} GPU has no driver', msg))
        elif nvidia and gpu.driver == 'nvidia' and module_params.get('nvidia_drm.modeset') not in ('Y', '1'):
            msg = 'nvidia_drm modeset is off: Wayland shows a black screen on its outputs.'
            alerts.append(Alert('nvidia-modeset', 'critical', 'NVIDIA display setup incomplete', msg))
        elif nvidia and gpu.driver == 'nouveau':
            msg = 'Games will be slow: the NVIDIA driver did not load.'
            alerts.append(Alert('nouveau', 'warning', 'Basic NVIDIA driver in use', msg))
    nvidia_loaded = any(g.vendor == 'NVIDIA' and g.driver == 'nvidia' for g in gpus)
    if nvidia_loaded and not any('nvidia' in d.lower() for d in vulkan_devices):
        msg = 'PS3/PS4/Switch games will fail or run on the slow GPU.'
        alerts.append(Alert('nvidia-vulkan', 'critical', 'NVIDIA Vulkan not working', msg))
    if len(gpus) > 1 and not any(g.connected for g in gpus):
        alerts.append(Alert('nodisplay', 'warning', 'No display detected', 'No GPU reports a connected screen.'))
    if errors := [line for line in kernel_log.splitlines() if KERNEL_ERRORS.search(line)]:
        msg = f'{len(errors)} driver error(s) at boot, see the health report.'
        alerts.append(Alert('kernel-gpu', 'warning', 'Graphics driver errors', msg))
    return alerts


def diagnose_storage(mounts: str, sys_root: Path = Path('/sys')) -> list[Alert]:
    device = next((line.split()[0] for line in mounts.splitlines() if line.split()[1:2] == ['/userdata']), None)
    if not device or not device.startswith('/dev/'):
        return []
    disk = re.sub(r'(?<=\d)p\d+$|(?<=[a-z])\d+$', '', Path(device).name)
    if read(sys_root / f'block/{disk}/queue/rotational') != '1':
        return []
    where = 'a USB hard disk' if 'usb' in os.path.realpath(sys_root / f'block/{disk}') else 'a hard disk'
    msg = f'Your games are on {where}: big games will load slowly and stutter. An SSD fixes this.'
    return [Alert('slow-disk', 'info', 'Games on a slow drive', msg)]


def es_get(path: str) -> int | None:
    try:
        with urllib.request.urlopen(f'{ES_API}{path}', timeout=2) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except urllib.error.URLError, OSError:
        return None


def game_running() -> bool:
    return es_get('/runningGame') not in (None, 201)


class Notifier:
    def __init__(self, *, popups: bool, cooldown: float = 600) -> None:
        self.popups = popups
        self.cooldown = cooldown
        self._last: dict[str, float] = {}

    def __call__(self, alert: Alert, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        if now - self._last.get(alert.key, -1e9) < self.cooldown:
            return False
        self._last[alert.key] = now
        _logger.info('[%s] %s: %s', alert.level, alert.title, alert.message)
        if self.popups:
            self._show(alert)
        return True

    @staticmethod
    def _show(alert: Alert) -> None:
        toast = shutil.which('batocera-toast')
        if toast and (os.environ.get('WAYLAND_DISPLAY') or os.environ.get('DISPLAY')):
            subprocess.Popen([toast, '--level', alert.level, alert.title, alert.message], start_new_session=True)
            return
        try:
            urllib.request.urlopen(f'{ES_API}/notify', data=f'{alert.title}: {alert.message}'.encode(), timeout=2)
        except urllib.error.URLError, OSError:
            pass


def session_env() -> None:
    for socket in sorted(Path('/var/run').glob('wayland-*')):
        if socket.is_socket():
            os.environ['XDG_RUNTIME_DIR'] = str(socket.parent)
            os.environ['WAYLAND_DISPLAY'] = socket.name
            return
    if Path('/tmp/.X11-unix/X0').exists():
        os.environ.setdefault('DISPLAY', ':0.0')


def run_boot() -> list[Alert]:
    params = {}
    if (modeset := read(Path('/sys/module/nvidia_drm/parameters/modeset'))) is not None:
        params['nvidia_drm.modeset'] = modeset
    vulkan = []
    if shutil.which('vulkaninfo'):
        vulkan = re.findall(r'deviceName\s*=\s*(.+)', run(['vulkaninfo', '--summary'], 20))
    kernel_errors = [line for line in run(['dmesg'], 10).splitlines() if KERNEL_ERRORS.search(line)]
    gpus = find_gpus()
    alerts = diagnose_gpus(gpus, module_params=params, vulkan_devices=vulkan, kernel_log='\n'.join(kernel_errors))
    alerts += diagnose_storage(read(Path('/proc/mounts')) or '') + check_storage()

    prime = {name: v for name in ('nvidia', 'amd', 'intel') if (v := read(Path(f'/var/tmp/{name}.prime')))}
    lines = [
        f'Batocera health report - {time.strftime("%Y-%m-%d %H:%M:%S")}',
        '',
        'GPUs:',
        *(
            f'  {g.pci} {g.vendor} driver={g.driver or "NONE"} cards={",".join(g.cards) or "-"} '
            f'connected={",".join(g.connected) or "-"}'
            for g in gpus
        ),
        f'Prime selection: {json.dumps(prime)}',
        f'Module parameters: {json.dumps(params)}',
        f'Vulkan devices: {vulkan}',
        '',
        'Problems found:' if alerts else 'Problems found: none',
        *(f'  [{a.level}] {a.title}: {a.message}' for a in alerts),
        '',
        'Kernel graphics errors:',
        *(f'  {line}' for line in kernel_errors[-30:]),
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text('\n'.join(lines) + '\n')
    return alerts


def run_watch(interval: float = 5) -> None:
    notify = Notifier(popups=run(['batocera-settings-get', 'health.popups'], 5).strip() not in ('0', 'false'))
    freeze = FreezeDetector()
    for _ in range(60):
        if game_running() or es_get('/isIdle') is not None:
            break
        time.sleep(5)
    session_env()
    for alert in run_boot():
        notify(alert)
    tick = 0
    while True:
        in_game = game_running()
        alerts = check_storage() + check_pressure(in_game=in_game)
        if tick % 12 == 0:
            alerts += check_temperatures(read_temperatures())
        tick += 1
        samples = [s for pid in process_tree() if (s := proc_state_and_ticks(pid))] if in_game else []
        if hang := freeze.update(samples, time.monotonic()):
            alerts.append(hang)
        for alert in alerts:
            notify(alert)
        time.sleep(interval)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Boot diagnosis and health pop-ups.')
    parser.add_argument('command', choices=('boot', 'watch', 'report'))
    args = parser.parse_args(argv)
    if args.command == 'report':
        print(read(REPORT) or 'No report yet: run batocera-health boot')
        return 0
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=LOG_FILE, level=logging.INFO, format='%(asctime)s %(message)s')
    if args.command == 'boot':
        for alert in run_boot():
            print(f'[{alert.level}] {alert.title}: {alert.message}')
        return 0
    try:
        os.nice(10)
    except OSError:
        pass
    run_watch()
    return 0


if __name__ == '__main__':
    sys.exit(main())
