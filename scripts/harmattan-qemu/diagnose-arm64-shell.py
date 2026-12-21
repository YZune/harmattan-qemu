#!/usr/bin/env python3
"""Capture actual PR1.3 shell startup failures; not a desktop acceptance test."""
import argparse
from collections import Counter
from functools import partial
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import struct
import subprocess
import sys
import time

SPEC = importlib.util.spec_from_file_location("display_smoke", Path(__file__).with_name("smoke-arm64-display.py"))
display = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(display)
XORG_SPEC = importlib.util.spec_from_file_location("xorg_smoke", Path(__file__).with_name("smoke-arm64-xorg.py"))
xorg = importlib.util.module_from_spec(XORG_SPEC)
XORG_SPEC.loader.exec_module(xorg)
CALC_SPEC = importlib.util.spec_from_file_location("calculator_smoke", Path(__file__).with_name("smoke-arm64-calculator.py"))
calculator = importlib.util.module_from_spec(CALC_SPEC)
CALC_SPEC.loader.exec_module(calculator)
POSE_SPEC = importlib.util.spec_from_file_location("orientation", Path(__file__).with_name("arm64-orientation.py"))
orientation = importlib.util.module_from_spec(POSE_SPEC)
POSE_SPEC.loader.exec_module(orientation)
SYSTEMUI_SPEC = importlib.util.spec_from_file_location("systemui", Path(__file__).with_name("arm64-systemui.py"))
systemui = importlib.util.module_from_spec(SYSTEMUI_SPEC)
SYSTEMUI_SPEC.loader.exec_module(systemui)
POWER_SPEC = importlib.util.spec_from_file_location("ui_power", Path(__file__).with_name("arm64-ui-power.py"))
ui_power = importlib.util.module_from_spec(POWER_SPEC)
POWER_SPEC.loader.exec_module(ui_power)
CLOCK_SPEC = importlib.util.spec_from_file_location("guest_clock", Path(__file__).with_name("arm64-clock.py"))
guest_clock = importlib.util.module_from_spec(CLOCK_SPEC)
CLOCK_SPEC.loader.exec_module(guest_clock)
ANIMATION_SPEC = importlib.util.spec_from_file_location("animations", Path(__file__).with_name("arm64-animations.py"))
animations = importlib.util.module_from_spec(ANIMATION_SPEC)
ANIMATION_SPEC.loader.exec_module(animations)
APP_VIEWPORT_SPEC = importlib.util.spec_from_file_location("app_viewport", Path(__file__).with_name("arm64-app-viewport.py"))
app_viewport = importlib.util.module_from_spec(APP_VIEWPORT_SPEC)
APP_VIEWPORT_SPEC.loader.exec_module(app_viewport)
BROWSER_SPEC = importlib.util.spec_from_file_location("browser", Path(__file__).with_name("arm64-browser.py"))
browser = importlib.util.module_from_spec(BROWSER_SPEC)
BROWSER_SPEC.loader.exec_module(browser)
SPLASH_SPEC = importlib.util.spec_from_file_location("splash", Path(__file__).with_name("arm64-splash.py"))
splash = importlib.util.module_from_spec(SPLASH_SPEC)
SPLASH_SPEC.loader.exec_module(splash)
STARTUP_SPEC = importlib.util.spec_from_file_location("startup", Path(__file__).with_name("arm64-startup.py"))
startup = importlib.util.module_from_spec(STARTUP_SPEC)
STARTUP_SPEC.loader.exec_module(startup)
BOOT_SPEC = importlib.util.spec_from_file_location("boot_animation", Path(__file__).with_name("arm64-boot-animation.py"))
boot_animation = importlib.util.module_from_spec(BOOT_SPEC)
BOOT_SPEC.loader.exec_module(boot_animation)
TRANSITION_SPEC = importlib.util.spec_from_file_location("transitions", Path(__file__).with_name("probe-arm64-transitions.py"))
transitions = importlib.util.module_from_spec(TRANSITION_SPEC)
TRANSITION_SPEC.loader.exec_module(transitions)
PERF_NAME = 'measure-arm64-interaction.py' if os.environ.get('HARMATTAN_UI_INTERACTION_PROBE') == '1' else 'measure-arm64-ui.py'
PERF_SPEC = importlib.util.spec_from_file_location("ui_performance", Path(__file__).with_name(PERF_NAME))
performance = importlib.util.module_from_spec(PERF_SPEC)
PERF_SPEC.loader.exec_module(performance)
KEYBOARD_SPEC = importlib.util.spec_from_file_location('keyboard', Path(__file__).with_name('arm64-keyboard.py'))
keyboard = importlib.util.module_from_spec(KEYBOARD_SPEC)
KEYBOARD_SPEC.loader.exec_module(keyboard)
CHINESE_SPEC = importlib.util.spec_from_file_location('chinese', Path(__file__).with_name('arm64-chinese.py'))
chinese = importlib.util.module_from_spec(CHINESE_SPEC)
CHINESE_SPEC.loader.exec_module(chinese)
LAUNCHER_SPEC = importlib.util.spec_from_file_location('launcher', Path(__file__).with_name('arm64-launcher.py'))
launcher = importlib.util.module_from_spec(LAUNCHER_SPEC)
LAUNCHER_SPEC.loader.exec_module(launcher)
NETWORK_SPEC = importlib.util.spec_from_file_location('network', Path(__file__).with_name('arm64-network.py'))
network = importlib.util.module_from_spec(NETWORK_SPEC)
NETWORK_SPEC.loader.exec_module(network)
STORAGE_SPEC = importlib.util.spec_from_file_location('storage', Path(__file__).with_name('arm64-storage.py'))
storage = importlib.util.module_from_spec(STORAGE_SPEC)
STORAGE_SPEC.loader.exec_module(storage)
AUDIO_SPEC = importlib.util.spec_from_file_location('audio', Path(__file__).with_name('arm64-audio.py'))
audio = importlib.util.module_from_spec(AUDIO_SPEC)
AUDIO_SPEC.loader.exec_module(audio)
CALL_SPEC = importlib.util.spec_from_file_location('call_simulation', Path(__file__).with_name('arm64-call-simulation.py'))
call_simulation = importlib.util.module_from_spec(CALL_SPEC)
CALL_SPEC.loader.exec_module(call_simulation)
LOCK_SPEC = importlib.util.spec_from_file_location('lockscreen', Path(__file__).with_name('arm64-lockscreen.py'))
lockscreen = importlib.util.module_from_spec(LOCK_SPEC)
LOCK_SPEC.loader.exec_module(lockscreen)
READINESS_SPEC = importlib.util.spec_from_file_location('readiness', Path(__file__).with_name('arm64-readiness.py'))
readiness = importlib.util.module_from_spec(READINESS_SPEC)
READINESS_SPEC.loader.exec_module(readiness)
LINUX_SPEC = importlib.util.spec_from_file_location('linux_offscreen', Path(__file__).with_name('linux-offscreen.py'))
linux_offscreen = importlib.util.module_from_spec(LINUX_SPEC)
LINUX_SPEC.loader.exec_module(linux_offscreen)
PHASES = ("bootstrap", "theme", "compositor", "home", "settled", "final")
LIBRARIES = {
    "/usr/bin/mcompositor": "52d29f7f90d03277ded463ebc3c5f33d",
    "/usr/bin/meegotouchhome": "f1baf59a510e9896e74ee4e5b7cde63c",
    "/usr/lib/libEGL.so.1": "2d33b733564f1adf8d2978f6e74efde2",
    "/usr/lib/libGLESv2.so.1": "061a075a2191fd79abd43640851c60b2",
    "/usr/lib/libEGL.so": "2d33b733564f1adf8d2978f6e74efde2",
    "/usr/lib/libGLESv2.so": "061a075a2191fd79abd43640851c60b2",
}


def validate_desktop_serial(data, with_input=False):
    data = data.replace(b"\r", b"")
    blocks = {}
    for phase in PHASES:
        begin = f"N00_SHELL_BEGIN_{phase}".encode()
        end = f"N00_SHELL_PHASE_{phase}_0".encode()
        lines = data.split(b"\n")[:-1]
        if lines.count(begin) != 1 or lines.count(end) != 1:
            raise ValueError("missing unique completed shell phase")
        matches = re.findall(rb"(?:^|\n)" + begin + rb"\n(.*?)\n" + end + rb"\n", data, re.DOTALL)
        if len(matches) != 1:
            raise ValueError("invalid shell phase boundaries")
        blocks[phase] = matches[0] + b"\n"
    for name, digest in LIBRARIES.items():
        matches = re.findall(rb"([0-9a-f]{32})  " + re.escape(name.encode()) + rb"\n", blocks["bootstrap"])
        if matches != [digest.encode()]:
            raise ValueError("original shell executable/library identity mismatch")
    if with_input:
        if len(re.findall(rb'^N00_SHELL_INPUT_REAL /dev/input/event\d+$', data, re.MULTILINE)) != 1 or b'N00_SHELL_INPUT_NOT_IMPLEMENTED' in data:
            raise ValueError("missing real input device")
        for capability in (b'mtev: caps: mtdata touch_major tracking_id position_x position_y',
                           b'mtev: position_x: 0 863', b'mtev: position_y: 0 479'):
            if capability not in data:
                raise ValueError("Xorg did not initialize the real MXT input axes")
    elif data.split(b"\n").count(b"N00_SHELL_INPUT_NOT_IMPLEMENTED") != 1:
        raise ValueError("input limitation must remain explicit")
    if any(error in data for error in (b"Fatal server error", b"X Error of failed request", b"Segmentation fault", b"std::bad_alloc")):
        raise ValueError("Xorg or shell process failure")
    errors = re.findall(rb"^(?:\[\s*\d+\.\d+\]\s+)?\(EE\) ([^\n]+)", data, re.MULTILINE)
    if any(error not in xorg.INPUT_ERRORS for error in errors):
        raise ValueError("unexpected Xorg error")
    if with_input and any(any(name in error for name in (b'mtev', b'Touchscreen', b'qemu-touchscreen')) for error in errors):
        raise ValueError("real touchscreen initialization failed")
    observations = []
    for phase in ("home", "settled"):
        block = blocks[phase]
        pids = {}
        for name, uid in (("Xorg", 0), ("mthemedaemon", 29999), ("mcompositor", 29999), ("meegotouchhome", 29999)):
            records = re.findall(rb"N00_SHELL_PROCESS " + name.encode() + rb" (\d+)\nName:\s*" + name.encode() +
                                 rb"\nState:\s*([RS])[^\n]*\nTgid:\s*(\d+)\nPid:\s*(\d+)\nPPid:[^\n]*\nTracerPid:\s*0\nUid:\s*(\d+)\s+\d+\s+\d+\s+\d+\n", block)
            if len(records) != 1:
                raise ValueError("shell process missing, stopped or traced")
            pid, state, tgid, actual_pid, actual_uid = records[0]
            if pid != tgid or pid != actual_pid or int(actual_uid) != uid:
                raise ValueError("shell process identity mismatch")
            pids[name] = int(pid)
        if len(re.findall(rb"^N00_X11_ROOT id=[0-9a-f]{8} size=864x480 depth=24$", block, re.MULTILINE)) != 1:
            raise ValueError("missing real X11 screen")
        managers = re.findall(rb"^N00_X11_WM check=([0-9a-f]{8}) self=([0-9a-f]{8})$", block, re.MULTILINE)
        owners = re.findall(rb"^N00_X11_COMPOSITOR owner=([0-9a-f]{8})$", block, re.MULTILINE)
        if len(managers) != 1 or len(owners) != 1 or int(owners[0], 16) == 0 or managers[0] != (owners[0], owners[0]):
            raise ValueError("WM check and compositor selection do not agree")
        clients = re.findall(rb"^N00_X11_CLIENTS ([0-9a-f,]+)$", block, re.MULTILINE)
        if len(clients) != 1:
            raise ValueError("missing managed client list")
        home_class = b"meegotouchhome\0Meegotouchhome\0".hex().encode()
        windows = re.findall(rb"^N00_X11_WINDOW id=([0-9a-f]{8}) map=2 geometry=864x480\+0\+0 pid=" +
                             str(pids["meegotouchhome"]).encode() + rb" class=" + home_class + rb"$", block, re.MULTILINE)
        if len(windows) != 1 or windows[0] not in clients[0].split(b",") or block.split(b"\n").count(b"N00_X11_INSPECT_OK") != 1:
            raise ValueError("actual Home window is not mapped and managed")
        observations.append({"pids": pids, "home_window": windows[0].decode(), "wm_window": owners[0].decode()})
    if observations[0] != observations[1]:
        raise ValueError("shell restarted or changed identity during observation")
    return {**observations[0], "runtime_md5": LIBRARIES,
            "known_input_errors": sorted(set(error.decode() for error in errors))}


def validate_scroll(data, home, initial, scrolled, restored):
    data = data.replace(b'\r', b'')
    for step in (1, 2):
        begin, end = f'N00_INPUT_SCROLL_{step}'.encode(), f'N00_INPUT_SCROLL_DONE_{step}'.encode()
        lines = data.split(b'\n')[:-1]
        if lines.count(begin) != 1 or lines.count(end) != 1:
            raise ValueError('missing or duplicated scroll observation')
        blocks = re.findall(rb'(?:^|\n)' + begin + rb'\n(.*?)\n' + end + rb'\n', data, re.DOTALL)
        if len(blocks) != 1:
            raise ValueError('invalid scroll observation boundaries')
        block = blocks[0]
        identity = (f"N00_X11_WINDOW id={home['home_window']} map=2 geometry=864x480+0+0 pid={home['pids']['meegotouchhome']} class=".encode()
                    + b'meegotouchhome\0Meegotouchhome\0'.hex().encode())
        manager = f"N00_X11_WM check={home['wm_window']} self={home['wm_window']}".encode()
        owner = f"N00_X11_COMPOSITOR owner={home['wm_window']}".encode()
        if any(block.split(b'\n').count(marker) != 1 for marker in (identity, manager, owner, b'N00_X11_INSPECT_OK')):
            raise ValueError('Home identity or compositor changed during scroll')
        clients = re.findall(rb'^N00_X11_CLIENTS ([0-9a-f,]+)$', block, re.MULTILINE)
        if len(clients) != 1 or home['home_window'].encode() not in clients[0].split(b','):
            raise ValueError('Home is not managed after scrolling')
    before, after, back = map(desktop_frame, (initial, scrolled, restored))
    if before != back:
        raise ValueError('reverse drag did not restore the initial Home pixels')
    header = len(b'P6\n864 480\n255\n')
    a, b = initial[header:], scrolled[header:]
    changed = sum(a[i:i + 3] != b[i:i + 3] for i in range(0, len(a), 3))
    if changed < 50000:
        raise ValueError('drag did not materially change Home content')
    return {'changed_pixels': changed, 'initial': before, 'scrolled': after,
            'restored': back, 'round_trip_exact': True}


def validate_desktop_host(data, renderer=None):
    lines = data.strip().split(b"\n")
    if len(lines) != 10:
        raise ValueError("unexpected shell GPU log")
    expected = {0: b"N00_GLES connect client=0 abi=1", 1: b"N00_GLES connect client=1 abi=2",
                3: b"N00_GLES connect client=2 abi=2", 5: b"N00_GLES disconnect client=1",
                6: b"N00_GLES disconnect client=2", 7: b"N00_GLES disconnect client=0"}
    if any(lines[index] != value for index, value in expected.items()):
        raise ValueError("unexpected shell client/worker lifecycle")
    for index, client in ((2, 1), (4, 2)):
        if not re.fullmatch(f"N00_GLES current client={client} es=2 renderer=".encode() + systemui.renderer_pattern(renderer), lines[index]):
            raise ValueError("missing the selected renderer context")
    render = re.fullmatch(rb"N00_GLES render compiles=(\d+) links=(\d+) uploads=(\d+) draws=(\d+) rejects=0", lines[8])
    summary = re.fullmatch(rb"N00_GLES summary calls=(\d+) swaps=(\d+) faults=0 workers=joined", lines[9])
    if not render or not summary or not all(int(value) > 0 for value in (*render.groups(), *summary.groups())):
        raise ValueError("missing rendering, rejected calls or incomplete worker exit")
    return dict(zip(("compiles", "links", "uploads", "draws", "calls", "swaps"),
                    map(int, (*render.groups(), *summary.groups()))), rejects=0, faults=0, workers_joined=True)


def validate_live_host(data, renderer=None):
    lines = data.strip().split(b'\n')
    if len(lines) != 5 or lines[0] != b'N00_GLES connect client=0 abi=1' or \
            lines[1] != b'N00_GLES connect client=1 abi=2' or lines[3] != b'N00_GLES connect client=2 abi=2':
        raise ValueError('unexpected native-window startup log; inspect qemu-stderr.log')
    for index, client in ((2, 1), (4, 2)):
        if not re.fullmatch(f'N00_GLES current client={client} es=2 renderer='.encode() + systemui.renderer_pattern(renderer), lines[index]):
            raise ValueError('missing the selected renderer context at startup')
    return {'gpu_contexts': 2, 'shutdown_summary_pending': True}


def desktop_frame(data):
    header = b"P6\n864 480\n255\n"
    if not data.startswith(header) or len(data) != len(header) + 864 * 480 * 3:
        raise ValueError("wrong desktop framebuffer dimensions or length")
    rgb = data[len(header):]
    colors = Counter(zip(rgb[::3], rgb[1::3], rgb[2::3]))
    non_black = 864 * 480 - colors[(0, 0, 0)]
    # This excludes black/few-colour probes, not a semantic image-recognition test.
    # Actual Home identity is independently checked above and PNGs are reviewed.
    if len(colors) < 4096 or non_black < 50000:
        raise ValueError("empty or simple test-pattern framebuffer")
    return {"rgb_sha256": hashlib.sha256(rgb).hexdigest(), "colors": len(colors), "non_black_pixels": non_black}


def validate_host_configuration(args, command):
    """The Linux experiment is explicit and limited to bounded offline runs."""
    linux = args.host_backend == 'linux-offscreen'
    live_session = getattr(args, 'linux_live_session', None)
    if getattr(args, 'linux_live_metrics', False) and not live_session:
        raise ValueError('live metrics require a live session')
    if not linux:
        if live_session:
            raise ValueError('live file bridge requires Linux offscreen')
        if args.host_renderer is not None or args.systemui_attempts != 15:
            raise ValueError('renderer selection and extended polling require Linux offscreen')
        return False
    if sys.platform != 'linux' or args.host_renderer is None:
        raise ValueError('Linux offscreen requires Linux and an exact llvmpipe renderer')
    systemui.renderer_pattern(args.host_renderer)
    if (args.network != 'off' or args.audio != 'off' or args.ca_certificates != 'off' or
            args.boot_animation or args.power != 'off' or
            args.call_simulation != 'off' or args.lockscreen != 'off' or
            args.startup_waits != 'ready'):
        raise ValueError('Linux offscreen supports only offline ready-startup runs')
    if args.profile and not live_session:
        raise ValueError('Linux profiles require the interactive live file bridge')
    if live_session and (not args.interactive or args.exit_on_ready or
                         args.rotation != 270 or not 1 <= args.timeout <= 1800):
        raise ValueError('live file bridge requires upright bounded interactive Linux')
    if not ((args.interactive and (args.exit_on_ready or live_session)) or
            (args.exercise_keyboard and args.exercise_transitions and not args.interactive)):
        raise ValueError('Linux offscreen requires bounded startup or keyboard/transition regression')
    if '-snapshot' not in command:
        raise ValueError('Linux offscreen requires the launcher snapshot command; profiles replace only its owned drive')
    for flag, expected in (('-display', 'none'), ('-nic', 'none')):
        if command.count(flag) != 1 or command[command.index(flag) + 1:command.index(flag) + 2] != [expected]:
            raise ValueError('Linux offscreen requires -display none and -nic none')
    if any(item in command for item in ('-net', '-netdev', '-qmp', '-serial', '-chardev', '-monitor', '-daemonize')):
        raise ValueError('Linux offscreen owns QMP stdio and private serial FIFOs')
    linux_offscreen.require_pillow()
    return True


def publish_storage_notice(live_bridge, profile):
    """Call only after the selected profile has acquired its lock and validated."""
    if live_bridge:
        live_bridge.set_storage(mode='persistent' if profile else 'disposable',
                                previous_exit_unclean=profile.previous_exit_unclean if profile else False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host-backend', choices=('cocoa', 'linux-offscreen'), default='cocoa')
    parser.add_argument('--linux-live-session', type=Path, help='local-only native frontend file bridge')
    parser.add_argument('--linux-live-metrics', action='store_true')
    parser.add_argument('--host-renderer', help='exact independently observed llvmpipe renderer; Linux only')
    parser.add_argument('--systemui-attempts', type=int, choices=(15, 30), default=15)
    parser.add_argument("--network", choices=("off", "user"), default="off")
    parser.add_argument('--power', choices=('off', 'sdk-bme'), default='off')
    parser.add_argument('--audio', choices=('off', 'pulse'), default='off')
    parser.add_argument('--media-library', action='store_true', help='start original Tracker in a disposable PR1.3 guest')
    parser.add_argument('--ca-certificates', choices=('off', 'host'), default='off')
    parser.add_argument('--browser-mode', choices=('original', 'basic'), default='original')
    parser.add_argument('--startup-waits', choices=('fixed', 'ready'), default='fixed')
    parser.add_argument('--profile', type=Path, help='private persistent disk directory; interactive mode only')
    parser.add_argument('--profile-base', type=Path, help='launcher-created private raw clone')
    parser.add_argument('--profile-image-tool', type=Path, help='matching qemu-img executable')
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument("--verify-desktop", action="store_true", help="require mapped Home, WM ownership and stable nonempty rendering; not input")
    parser.add_argument("--exercise-input", action="store_true", help="diagnose real MXT scroll input after desktop settles")
    parser.add_argument("--verify-input", action="store_true", help="require real Xorg MXT input, changed Home pixels and exact drag restoration")
    parser.add_argument("--rotation", type=int, choices=(0, 90, 180, 270), default=0)
    parser.add_argument("--interactive", action="store_true", help="validate startup, then keep the native window running until closed")
    parser.add_argument('--exit-on-ready', action='store_true', help='bounded startup diagnostic using the interactive readiness gates')
    parser.add_argument('--call-simulation', choices=('off', 'on'), default='off', help='isolated synthetic calls in original call-ui')
    parser.add_argument('--call-lockscreen', action='store_true', help='original locked-call event bridge on the private call bus')
    parser.add_argument('--call-simulation-test', action='store_true', help='exercise the explicitly enabled simulator before bounded exit')
    parser.add_argument('--lockscreen', choices=('off', 'on'), default='off')
    parser.add_argument('--lockscreen-test', action='store_true', help='bounded original lock/clock/swipe regression')
    parser.add_argument('--boot-animation', type=Path, help='private raw clone containing the original boot movie; interactive Cocoa only')
    parser.add_argument("--device-orientation", choices=('display', 'disabled', 'top', 'left', 'bottom', 'right'),
                        help="virtual ContextKit pose; default follows display in interactive mode, disabled in historical diagnostics")
    parser.add_argument("--exercise-orientation", action="store_true", help="Calendar portrait/landscape/portrait and Home regression")
    parser.add_argument("--system-ui", choices=('on', 'off'), help="original statusbar provider; on by default for interactive use, off in historical diagnostics")
    parser.add_argument("--clock", choices=('host', 'off'), help="synchronize host UTC and local timezone; defaults to host with System UI, otherwise off")
    parser.add_argument('--input-method', choices=('on', 'off'), help='original Maliit keyboard; defaults on for interactive use')
    parser.add_argument('--exercise-keyboard', action='store_true', help='original Notes typing, deletion, symbol layout, save and reopen before Calculator regression')
    parser.add_argument('--chinese', action='store_true', help='PR1.3 Simplified Chinese locale, catalogs and Sogou Pinyin keyboard layout')
    parser.add_argument('--exercise-pinyin', action='store_true', help='Chinese Notes/Pinyin typing, candidate commit, save and database verification')
    parser.add_argument("--compositor-animations", choices=('on', 'off'), help="process-local matrix correction; on by default for interactive use, off in historical diagnostics")
    parser.add_argument('--compositor-fbo-fix', action='store_true', help='Linux-only correction for one pinned original compositor framebuffer callsite')
    parser.add_argument('--display-handoff', choices=('on', 'off'), help='opt-in real-pixel overlay handoff; currently requires splash off')
    parser.add_argument("--splash", choices=('on', 'off'), help="experimental original launch-splash protocol; off by default pending compositor regression")
    parser.add_argument("--exercise-startup-input", action="store_true", help="discard early MXT clicks, then run normal Calculator input after startup release")
    parser.add_argument("--exercise-calculator", action="store_true", help="diagnose a real Home tap launching Calculator; not app acceptance")
    parser.add_argument("--exercise-transitions", action="store_true", help="sample app open/return/resume intermediate RAM frames; not display FPS")
    parser.add_argument("--measure-performance", action="store_true", help="bounded CPU and guest framebuffer observations using the Calculator workflow; not FPS")
    parser.add_argument('--launcher', choices=('direct', 'original'), default='direct',
                        help='application dispatch: existing QEMU direct invoker (default) or original PR1.3 invoker/applauncherd/M booster')
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    try:
        linux_on = validate_host_configuration(args, command)
    except (ValueError, RuntimeError) as error:
        parser.error(str(error))
    live_bridge = None
    try:
        if args.linux_live_session:
            bridge_spec = importlib.util.spec_from_file_location('linux_live_bridge', Path(__file__).with_name('linux-live-bridge.py'))
            bridge_module = importlib.util.module_from_spec(bridge_spec)
            bridge_spec.loader.exec_module(bridge_module)
            live_bridge = bridge_module.Session(args.linux_live_session, metrics=args.linux_live_metrics)
            live_bridge.start_startup_heartbeat()
        return run_session(args, command, linux_on, live_bridge, parser)
    except BaseException as error:
        # Preparation can fail before QEMU and its cleanup block exist.
        if live_bridge and live_bridge.state['state'] not in ('error', 'cancelled', 'exited'):
            live_bridge.finish(passed=False, error=f'{type(error).__name__}: {error}')
        raise
    finally:
        if live_bridge:
            live_bridge.stop_startup_heartbeat()


def run_session(args, command, linux_on, live_bridge, parser):
    checkpoint = live_bridge.check_startup_cancel if live_bridge else lambda: None
    checkpoint()
    if args.browser_mode == 'basic' and args.network != 'user':
        parser.error('basic browser mode requires --network user')
    if args.exit_on_ready and (not args.interactive or args.profile or args.boot_animation):
        parser.error('bounded startup requires interactive readiness with an independent snapshot and no boot movie')
    if args.media_library and (args.profile or args.startup_waits != 'ready'):
        parser.error('the original media library requires a disposable guest and readiness checks')
    if args.call_lockscreen and (args.call_simulation != 'on' or args.lockscreen != 'on'):
        raise ValueError('Locked calls require explicit call simulation and original lock UI')
    call_simulation.validate_configuration(args.call_simulation, interactive=args.interactive,
        ready=args.startup_waits == 'ready', profile=args.profile, rotation=args.rotation,
        test=args.call_simulation_test)
    if args.call_simulation_test and not args.exit_on_ready:
        parser.error('call simulation tests require bounded startup exit')
    if args.lockscreen == 'on' and (not args.interactive or args.startup_waits != 'ready' or args.rotation != 270 or args.system_ui == 'off'):
        parser.error('lock UI requires upright interactive readiness and original System UI')
    if args.lockscreen_test and (args.lockscreen != 'on' or not args.exit_on_ready or args.call_simulation_test):
        parser.error('lock UI tests require their own bounded startup run')
    if args.profile and (not args.interactive or not args.profile_base or not args.profile_image_tool):
        parser.error('profiles require interactive mode and the launcher\'s private base/image tool')
    if not args.profile and (args.profile_base or args.profile_image_tool):
        parser.error('profile inputs require a profile directory')
    if args.launcher == 'original' and args.profile:
        parser.error('the original PR1.3 launcher requires a disposable snapshot; unset the persistent profile')
    if args.boot_animation and not args.interactive:
        parser.error('boot presentation is only used by interactive Cocoa startup')
    if args.exercise_keyboard and (args.interactive or args.rotation != 270 or args.measure_performance or not args.exercise_transitions):
        parser.error('keyboard regression requires its own upright transition diagnostic')
    if args.exercise_startup_input:
        if args.interactive or args.exercise_calculator or args.exercise_transitions or args.exercise_orientation or args.measure_performance or args.rotation != 270:
            parser.error('startup input regression requires its own 270-degree Calculator sequence')
        args.exercise_calculator = True
    if args.exercise_transitions:
        if args.exercise_calculator or args.measure_performance or args.exercise_orientation or args.rotation != 270:
            parser.error('transition diagnosis requires its own 270-degree Calculator input sequence')
        args.exercise_calculator = True
    if args.measure_performance:
        if args.exercise_calculator:
            parser.error('choose either Calculator diagnosis or performance measurement')
        args.exercise_calculator = True
    if args.exercise_calculator and (args.interactive or args.exercise_input or args.verify_input or args.verify_desktop):
        parser.error('calculator diagnosis uses its own input sequence')
    if args.interactive and (args.exercise_input or args.verify_input or args.verify_desktop):
        parser.error('interactive mode does not inject automatic test gestures')
    if args.verify_input:
        args.exercise_input = True
    if args.verify_desktop and args.exercise_input:
        parser.error('use --verify-input for the input profile, not --verify-desktop')
    if args.exercise_orientation:
        if args.interactive or args.measure_performance or args.exercise_input or args.verify_desktop or args.rotation != 270:
            parser.error('orientation regression requires its own 270-degree input sequence')
        if args.device_orientation not in (None, 'display', 'left'):
            parser.error('orientation regression starts in upright display orientation')
        args.device_orientation = 'display'
    edge = orientation.select_edge(args.device_orientation, args.interactive, args.rotation)
    systemui_on = systemui.enabled(args.system_ui, args.interactive)
    keyboard_on = systemui.enabled(args.input_method, args.interactive)
    if keyboard_on and (not systemui_on or args.measure_performance):
        parser.error('keyboard requires original System UI and a separate non-performance regression')
    if args.exercise_keyboard and not keyboard_on:
        parser.error('keyboard regression requires the original input method')
    if args.chinese and not keyboard_on:
        parser.error('Chinese session requires the original Maliit keyboard')
    if args.exercise_pinyin:
        if not args.chinese:
            parser.error('Pinyin regression requires --chinese')
        if (args.interactive or args.rotation != 270 or args.measure_performance or args.exercise_keyboard
                or args.exercise_calculator or args.exercise_orientation or args.exercise_input
                or args.verify_desktop or args.exercise_startup_input):
            parser.error('Pinyin regression requires its own upright non-interactive diagnostic')
    if args.exercise_startup_input and not systemui_on:
        parser.error('startup input regression requires original System UI')
    animations_on = animations.enabled(args.compositor_animations, args.interactive)
    splash_on = splash.enabled(args.splash, args.interactive)
    handoff_on = args.display_handoff == 'on'
    if args.compositor_fbo_fix and (not linux_on or not animations_on or not handoff_on or splash_on):
        parser.error('compositor FBO correction requires Linux, animations, handoff and splash off')
    if handoff_on and (not animations_on or splash_on):
        parser.error('display handoff requires compositor animations on and splash off')
    if splash_on and (not animations_on or args.measure_performance):
        parser.error('splash requires animation adaptation and a separate non-performance regression')
    if animations_on and (not systemui_on or args.measure_performance):
        parser.error('animation adaptation requires System UI and a separate non-performance regression')
    if systemui_on and args.measure_performance:
        parser.error('System UI requires its own non-performance regression; historical performance baselines are unchanged')
    if args.launcher == 'original':
        if linux_on:
            parser.error('the original applauncherd launcher is a macOS/Cocoa guest experiment only')
        if not (systemui_on and keyboard_on):
            parser.error('the original applauncherd launcher requires the original System UI and Maliit keyboard')
        if splash_on:
            parser.error('the original launcher does not use the QEMU direct-invoker splash adapter')
        if (args.power != 'off' or args.media_library or args.call_simulation == 'on'
                or args.lockscreen == 'on' or args.exercise_startup_input or args.exercise_input
                or args.verify_input or args.verify_desktop):
            parser.error('the original launcher is limited to the Calculator/Notes diagnostics in this stage')
    host_validator = partial(systemui.validate_host if systemui_on else validate_desktop_host,
                             renderer=args.host_renderer)
    ui_service = {'enabled': systemui_on}
    if systemui_on:
        ui_service['validator_sha256'] = hashlib.sha256(Path(systemui.__file__).read_bytes()).hexdigest()
    clock_mode = args.clock or ('host' if systemui_on else 'off')
    clock_on = guest_clock.enabled(clock_mode)
    clock_info = {'enabled': clock_on, 'mode': clock_mode}
    timezone_payload = None
    if clock_on:
        checkpoint()
        timezone_payload, metadata = guest_clock.prepare()
        clock_info.update(metadata)
        clock_info['validator_sha256'] = hashlib.sha256(Path(guest_clock.__file__).read_bytes()).hexdigest()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command or "-snapshot" not in command or args.timeout <= 0:
        parser.error("a positive timeout and QEMU -snapshot are required")
    command = ui_power.prepare_command(command, args.power)
    ui_power.validate_configuration(args.power, system_ui=systemui_on,
        profile=args.profile, environment=os.environ, command=command)
    power_on = args.power == 'sdk-bme'
    overlap_home = (not linux_on and keyboard_on and args.startup_waits == 'ready'
                    and args.launcher != 'original')
    # SDK power, software rendering and the session with original media
    # credentials can first receive the root event when Home maps.
    early_home = (overlap_home or power_on or linux_on or (args.media_library and animations_on))
    if args.launcher == 'original':
        early_home = False
    if power_on and args.startup_waits != 'ready':
        parser.error('SDK BME requires ready startup checks')
    power_info = {'enabled': power_on, 'mode': args.power, 'full_services': False}
    pose = {'enabled': edge is not None}
    if edge is not None:
        checkpoint()
        pose_binary, pose_script, pose_info = orientation.prepare()
        pose.update(pose_info, mode=args.device_orientation or 'display', edge=edge)
    animation_info = {'enabled': animations_on}
    if animations_on:
        checkpoint()
        animation_binary, metadata = animations.prepare(splash=splash_on, handoff=handoff_on, fbo=args.compositor_fbo_fix)
        animation_info.update(metadata)
    splash_info = {'enabled': splash_on}
    helper_payloads = {}
    media_info = {'enabled': args.media_library}
    if args.media_library:
        name = 'media-library-guest.sh'
        helper_payloads[name] = Path(__file__).with_name(name).read_bytes()
        media_info['helper_sha256'] = hashlib.sha256(helper_payloads[name]).hexdigest()
    if args.lockscreen == 'on':
        helper_payloads.update(lockscreen.payloads())
    call_info = {'enabled': args.call_simulation == 'on'}
    if call_info['enabled']:
        checkpoint()
        call_payloads, call_info = call_simulation.prepare(locked=args.call_lockscreen)
        helper_payloads.update(call_payloads)
    if power_on:
        helper_payloads['ui-sdk-power-guest.sh'] = Path(__file__).with_name('ui-sdk-power-guest.sh').read_bytes()
    browser_info = {'enabled': False}
    if args.network == 'user':
        checkpoint()
        browser_payloads, browser_info = browser.prepare(args.browser_mode)
        helper_payloads.update(browser_payloads)
    # The Linux profile path covers original applications, not the Cocoa-only
    # FBReader viewport adaptation or its additional application acceptance.
    app_viewport_info = {'profile_helpers_prepared': bool(args.profile and not linux_on)}
    if args.profile and not linux_on:
        checkpoint()
        app_payloads, metadata = app_viewport.prepare()
        helper_payloads.update(app_payloads)
        app_viewport_info.update(metadata)
    keyboard_info = {'enabled': keyboard_on}
    if keyboard_on:
        checkpoint()
        keyboard_payloads, metadata = keyboard.prepare(exercise=args.exercise_keyboard or args.exercise_pinyin)
        helper_payloads.update(keyboard_payloads)
        keyboard_info.update(metadata)
    chinese_info = {'enabled': args.chinese}
    if args.chinese:
        checkpoint()
        chinese_payloads, metadata = chinese.prepare()
        helper_payloads.update(chinese_payloads)
        chinese_info.update(metadata)
    launcher_info = {'mode': args.launcher}
    if args.launcher == 'original':
        checkpoint()
        launcher_payloads, metadata = launcher.prepare()
        helper_payloads.update(launcher_payloads)
        launcher_info.update(metadata)
    pinyin_result = None
    if splash_on:
        checkpoint()
        splash_payloads, metadata = splash.prepare()
        helper_payloads.update(splash_payloads)
        splash_info.update(metadata)
    guard_on = args.interactive or args.exercise_startup_input
    guard_info = {'enabled': guard_on}
    if guard_on:
        checkpoint()
        guard_payloads, metadata = startup.prepare()
        helper_payloads.update(guard_payloads)
        guard_info.update(metadata)
    if args.startup_waits == 'ready':
        for name in ('N00X11.pm', 'wait-shell-ready-guest.pl'):
            helper_payloads[name] = Path(__file__).with_name(name).read_bytes()
    checkpoint()
    out = args.output.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    boot_info = {'enabled': False}
    boot_environment = {}
    if args.interactive and not linux_on:
        boot_environment['N00_COCOA_TRACKPAD_READY'] = str(out / 'trackpad-ready')
    lock_control = lockscreen.Control(out) if args.lockscreen == 'on' else None
    if lock_control:
        boot_environment.update(lock_control.environment())
    if args.boot_animation:
        checkpoint()
        movie_environment, boot_info = boot_animation.prepare(args.boot_animation, out / 'boot', args.rotation)
        boot_environment.update(movie_environment)
    guest = Path(__file__).with_name("diagnose-shell-guest.sh").read_bytes()
    inspector = Path(__file__).with_name("inspect-shell-x11.pl").read_bytes()
    qemu_digest = hashlib.sha256(Path(command[0]).read_bytes()).hexdigest()
    runner_digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    calculator_digest = hashlib.sha256(Path(calculator.__file__).read_bytes()).hexdigest()
    performance_digest = hashlib.sha256(Path(performance.__file__).read_bytes()).hexdigest()
    timings = {'stage_spans': [],
        'stage_span_accounting': 'Host monotonic seconds from the unchanged startup timer. '
            'Exclusive spans do not overlap the existing phase durations or one another; '
            'nested spans are already included in their named parent. Coverage is partial; '
            'do not add nested spans to totals. Completed spans only.'}
    measurements = None
    started = time.monotonic()
    deadline = started + args.timeout
    if linux_on:
        serial, child = linux_offscreen.PipeSerial(out / 'serial-pipe', deadline), None
    else:
        serial, child = socket.socketpair()
    process = None
    profile_session = None
    profile_synced = False
    audio_output = None
    shutdown_request = out / 'storage-shutdown.request'
    phases = {}
    control = []
    control_path = None
    if not linux_on and (args.interactive or args.measure_performance):
        control_path = str(out / 'control.sock')
        if len(os.fsencode(control_path)) >= 104:
            parser.error('workspace path too long for the local QMP socket')
        control = ['-qmp', f'unix:{control_path},server=on,wait=off']

    def raw_frame(name):
        return display.native_ppm((out / f'{name}.ppm').read_bytes(), args.rotation)

    startup_spans_finished = False

    def record_span(name, began, *, parent=None):
        if startup_spans_finished:
            return
        ended = time.monotonic()
        timings['stage_spans'].append({'name': name,
            'accounting': 'nested' if parent else 'exclusive', 'parent': parent,
            'start_seconds': round(began - started, 6),
            'end_seconds': round(ended - started, 6),
            'wall_seconds': round(ended - began, 6)})

    try:
        ca_info = {'enabled': False}
        ca_payload = None
        if args.ca_certificates == 'host':
            if args.network != 'user':
                raise ValueError('host CA certificates require SDK Ethernet')
            ca_spec = importlib.util.spec_from_file_location('certificates', Path(__file__).with_name('arm64-certificates.py'))
            certificates = importlib.util.module_from_spec(ca_spec)
            ca_spec.loader.exec_module(certificates)
            ca_payload, ca_info = certificates.host_store()
        if args.audio == 'pulse':
            if args.network != 'user':
                raise ValueError('PulseAudio output requires SDK Ethernet')
            audio_output = audio.Output(out / 'audio')
        if args.profile:
            profile_session = storage.Profile(args.profile, args.profile_base, args.profile_image_tool)
            command = storage.persistent_command(command, profile_session.disk)
            if not linux_on:
                boot_environment['N00_COCOA_STORAGE_SHUTDOWN'] = str(shutdown_request)
        publish_storage_notice(live_bridge, profile_session)
        with (out / "serial.log").open("xb") as log, (out / "qemu-stderr.log").open("xb") as errors:
            chardev = (f'pipe,id=n00serial,path={serial.path}' if linux_on
                       else f'socket,id=n00serial,fd={child.fileno()}')
            checkpoint()
            process = subprocess.Popen(command + control + ["-qmp", "stdio", "-chardev",
                chardev, "-serial", "chardev:n00serial", "-monitor", "none"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors,
                env=display.qemu_environment() | boot_environment,
                pass_fds=((child.fileno(),) if child else ()) + ((profile_session.fd,) if profile_session else ()), bufsize=0)
            if child:
                child.close()
            qmp = display.QMP(process, deadline)

            def drain(seconds):
                end = time.monotonic() + seconds
                first = True
                while first or time.monotonic() < end:
                    first = False
                    checkpoint()
                    if process.poll() is not None:
                        raise RuntimeError('QEMU exited during performance observation')
                    if select.select([serial], [], [], min(0.2, max(0, end - time.monotonic())))[0]:
                        chunk = serial.recv(65536)
                        if not chunk:
                            raise RuntimeError('QEMU serial closed during measurement')
                        log.write(chunk); log.flush()
                        if any(marker in chunk for marker in display.FATAL):
                            raise RuntimeError('guest failure during performance measurement')

            def capture(name, *, parent=None, raw_only=False):
                capture_started = time.monotonic()
                # Freeze guest execution for a consistent capture. Avoid
                # resuming vCPUs inside a display-update coroutine nested in
                # the legacy synchronous MMC/DMA path. Rendering/input between
                # captures remains live; this does not repair MMC concurrency.
                qmp.call('stop')
                try:
                    for ext in (('ppm',) if linux_on or raw_only else ('ppm', 'png')):
                        qmp.call('screendump', {'filename': str(out / f'{name}.{ext}'), 'format': ext})
                    if linux_on and not raw_only:
                        linux_offscreen.export_png(out / f'{name}.ppm', out / f'{name}.png')
                finally:
                    qmp.call('cont')
                if parent is None and name not in PHASES:
                    parent = 'diagnostic_probe'
                record_span('capture.' + name, capture_started, parent=parent)

            def serial_line_seen(marker):
                return marker in (out / 'serial.log').read_bytes().replace(b'\r', b'').split(b'\n')[:-1]

            def wait_line(marker):
                if serial_line_seen(marker):
                    return
                display.wait_serial(serial, process, log,
                    lambda data: marker in data.split(b"\n")[:-1], deadline, checkpoint=checkpoint)

            display.wait_serial(serial, process, log,
                lambda data: b"shell ready" in data and b"/ # " in data, deadline, checkpoint=checkpoint)
            timings['boot_to_serial_shell_seconds'] = time.monotonic() - started
            preparation_started = time.monotonic()
            serial.sendall(b"dmesg -n 1; stty -echo; PS2=''; printf '\\nN00_SHELL_UPLOAD_READY\\n'\n")
            wait_line(b"N00_SHELL_UPLOAD_READY")
            if os.environ.get('HARMATTAN_UI_IDLE_PROFILE', '').startswith('wfi'):
                # The original UART driver ignores RX during the first jiffy
                # after its sleep timeout. A host serial burst can therefore
                # lose a command prefix. Keep only the diagnostic UART awake;
                # CPU WFI remains enabled. The setting is snapshot-local.
                serial.sendall(b"test -f /sys/devices/platform/serial8250.2/sleep_timeout && "
                    b"printf '0\\n' > /sys/devices/platform/serial8250.2/sleep_timeout && "
                    b"test \"$(cat /sys/devices/platform/serial8250.2/sleep_timeout)\" = 0 && "
                    b"printf '\\nN00_IDLE_UART_AWAKE\\n'\n")
                wait_line(b'N00_IDLE_UART_AWAKE')
            if profile_session:
                storage.prepare_guest(serial, process, log, display)
            if args.network == 'user':
                network_result = network.configure(serial, process, log, deadline, display)
                (out / 'network-result.json').write_text(json.dumps(network_result, indent=2) + '\n')
            def upload(payload, target, tag):
                upload_started = time.monotonic()
                serial.sendall(f"/usr/bin/perl -ne 'chomp; print pack(\"H*\",$_)' > {target} <<'{tag}'\n".encode())
                encoded = payload.hex()
                for start in range(0, len(encoded), 76):
                    serial.sendall(encoded[start:start + 76].encode() + b"\n")
                serial.sendall(f"{tag}\nprintf '\\n{tag}_DONE\\n'\n".encode())
                wait_line(f"{tag}_DONE".encode())
                record_span('upload.' + tag, upload_started, parent='guest_preparation')

            def upload_batch(items):
                batch_started = time.monotonic()
                packed = bytearray()
                for payload, target in items:
                    target_bytes = target.encode()
                    packed.extend(struct.pack('<II', len(target_bytes), len(payload)))
                    packed.extend(target_bytes)
                    packed.extend(payload)
                compressed = gzip.compress(bytes(packed), compresslevel=6, mtime=0)
                serial.sendall(
                    b"/usr/bin/perl -e '"
                    b"use strict; use warnings; use Fcntl qw(O_WRONLY O_CREAT O_TRUNC); "
                    b"my $gz_path = \"/tmp/n00-batch-upload.gz\"; "
                    b"sysopen(my $out, $gz_path, O_WRONLY | O_CREAT | O_TRUNC, 0600) or die $!; "
                    b"while (<STDIN>) { chomp; my $raw = pack(\"H*\", $_); my $w = syswrite($out, $raw); defined($w) && $w == length($raw) or die $!; } "
                    b"close $out or die $!; "
                    b"open(my $in, \"-|\", \"/bin/gzip\", \"-dc\", $gz_path) or die $!; binmode $in; "
                    b"sub exact { my ($fh, $n) = @_; my $buf = \"\"; while (length($buf) < $n) { "
                    b"my $r = sysread($fh, my $chunk, $n - length($buf)); defined($r) or die \"read: $!\"; $r > 0 or die \"truncated\"; $buf .= $chunk; } return $buf; } "
                    b"while (1) { my $hdr = \"\"; while (length($hdr) < 8) { "
                    b"my $r = sysread($in, my $chunk, 8 - length($hdr)); defined($r) or die \"header read: $!\"; "
                    b"if ($r == 0) { last if length($hdr) == 0; die \"truncated header\"; } $hdr .= $chunk; } "
                    b"last if length($hdr) == 0; "
                    b"my ($plen, $dlen) = unpack(\"VV\", $hdr); $plen > 0 or die \"empty path\"; "
                    b"my $path = exact($in, $plen); my $data = exact($in, $dlen); "
                    b"sysopen(my $f, $path, O_WRONLY | O_CREAT | O_TRUNC, 0644) or die $!; "
                    b"my $off = 0; while ($off < $dlen) { my $w = syswrite($f, $data, $dlen - $off, $off); defined($w) && $w > 0 or die $!; $off += $w; } "
                    b"close $f or die $!; } "
                    b"close $in or die \"gzip failed\"; unlink $gz_path or die $!; "
                    b"print \"\\nN00_BATCH_UPLOAD_OK\\n\";"
                    b"' <<'N00_BATCH_UPLOAD'\n"
                )
                encoded = compressed.hex()
                for start in range(0, len(encoded), 76):
                    serial.sendall(encoded[start:start + 76].encode() + b"\n")
                serial.sendall(b"N00_BATCH_UPLOAD\nprintf '\\nN00_BATCH_UPLOAD_EXIT_%s\\nN00_BATCH_UPLOAD_DONE\\n' $?\n")
                wait_line(b'N00_BATCH_UPLOAD_DONE')
                batch_data = (out / 'serial.log').read_bytes().replace(b'\r', b'')
                if (re.findall(rb'^N00_BATCH_UPLOAD_EXIT_(\d+)$', batch_data, re.M) != [b'0'] or
                        batch_data.splitlines().count(b'N00_BATCH_UPLOAD_OK') != 1):
                    raise ValueError('guest helper batch upload failed')
                record_span('upload.batch', batch_started, parent='guest_preparation')

            if helper_payloads:
                serial.sendall(b'mkdir -m 0755 /tmp/n00-ui-helpers\n')
            batch_items = [(guest, '/tmp/n00-shell-guest.sh'), (inspector, '/tmp/n00-shell-x11.pl')]
            if audio_output:
                batch_items.append((audio_output.cookie, '/tmp/n00-audio.cookie'))
            if clock_on:
                batch_items.append((timezone_payload, guest_clock.GUEST_TIMEZONE))
            for name, payload in helper_payloads.items():
                batch_items.append((payload, f'{splash.HELPER_ROOT}/{name}'))
            if animations_on:
                batch_items.append((animation_binary, animations.HELPER))
            if edge is not None:
                batch_items.append((pose_binary, '/tmp/n00-orientation-provider'))
                batch_items.append((pose_script, '/tmp/n00-orientation-guest.sh'))
            upload_batch(batch_items)
            if ca_payload:
                certificates.install(serial, wait_line, upload, out, ca_payload, ca_info)
                (out / 'ca-certificates.json').write_text(json.dumps(ca_info, indent=2) + '\n')
            if audio_output:
                serial.sendall(b'chown user /tmp/n00-audio.cookie && chmod 0600 /tmp/n00-audio.cookie\n')
                serial.sendall(f'export N00_UI_AUDIO_SERVER={audio_output.guest_server}\n'.encode())
            clock_snapshot = None
            if clock_on:
                clock_snapshot = guest_clock.snapshot()
                serial.sendall(guest_clock.guest_sync_command(clock_snapshot, clock_info['timezone_md5']))
                wait_line(b'N00_CLOCK_SYNC_FINISHED')
                guest_clock.validate_sync((out / 'serial.log').read_bytes(), clock_snapshot['epoch'],
                                          clock_info['timezone_md5'])
                clock_info.update(sync_requested_epoch=clock_snapshot['epoch'],
                                  sync_requested_utc=clock_snapshot['utc'])
            if args.call_lockscreen:
                serial.sendall(b'export N00_CALL_LOCKSCREEN=on\n')
            if browser_info['enabled']:
                browser.install(serial, wait_line, upload, out, browser_info)
            if splash_on:
                serial.sendall(b'export N00_UI_SPLASH=1\n')
            if guard_on:
                serial.sendall(b'export N00_UI_STARTUP_GUARD=1\n')
            if args.startup_waits == 'ready':
                serial.sendall(b'export N00_UI_READY_WAITS=1\n')
                if args.exercise_startup_input:
                    serial.sendall(b'export N00_UI_SETTLED_SLEEP=5\n')
            if args.media_library:
                serial.sendall(b'export N00_UI_MEDIA_LIBRARY=1\n')
            if linux_on:
                serial.sendall(b'export N00_UI_POLL_READINESS_FIRST=1\n')
            if systemui_on:
                serial.sendall(b'export N00_UI_SYSTEMUI=1\n')
                if linux_on:
                    serial.sendall(f'export N00_UI_SYSTEMUI_ATTEMPTS={args.systemui_attempts}\n'.encode())
            if keyboard_on:
                serial.sendall(b'export N00_UI_KEYBOARD=1\n')
            if args.chinese:
                serial.sendall(b'export N00_UI_CHINESE=1\n')
            if args.launcher == 'original':
                serial.sendall(b'export N00_UI_LAUNCHER=original\n')
            if os.environ.get('HARMATTAN_UI_GCONF_REPORT') == '1':
                serial.sendall(b'export N00_UI_GCONF_REPORT=1\n')
            if os.environ.get('HARMATTAN_UI_GCONF_SEED') == '1':
                serial.sendall(b'export N00_UI_GCONF_SEED=1\n')
            if animations_on:
                serial.sendall(b'export N00_UI_ANIMATIONS=1\n')
                if args.compositor_fbo_fix:
                    serial.sendall(b'export N00_UI_COMPOSITOR_FBO_FIX=1\n')
            if edge is not None:
                serial.sendall(f'export N00_UI_TOP_EDGE={edge}\n'.encode())
            if (args.exercise_input or args.interactive or args.exercise_calculator
                    or args.exercise_orientation or args.exercise_pinyin):
                serial.sendall(b"export N00_SHELL_INPUT=1\n")
            if power_on:
                ui_power.run_phase(serial, wait_line, out, 'start', power_info)
            record_span('guest_preparation', preparation_started)
            def start_home():
                home_started = time.monotonic()
                if args.boot_animation:
                    boot_animation.signal(out / 'boot', 'play')
                serial.sendall(b"printf '\\n'; sh /tmp/n00-shell-guest.sh home-start; printf '\\nN00_HOME_START_EXIT_%s\\nN00_HOME_START_DONE\\n' $?\n")
                wait_line(b'N00_HOME_START_DONE')
                if re.findall(rb'^N00_HOME_START_EXIT_(\d+)$', (out / 'serial.log').read_bytes().replace(b'\r', b''), re.M) != [b'0']:
                    raise ValueError('original Home did not finish window initialization')
                record_span('service.home_start', home_started, parent='phases.' + phase)

            settled_reference = None

            def settle_home(parent, prerequisite=None):
                nonlocal settled_reference
                cached_capture = None
                cached_frame = None
                cached_valid = False

                def observe_home():
                    nonlocal cached_capture, cached_frame, cached_valid
                    # The comparison reads PPM. Skip PNG encoding during the
                    # longer Cocoa observation while the input method starts.
                    capture('home-readiness', parent=parent, raw_only=overlap_home)
                    captured = (out / 'home-readiness.ppm').read_bytes()
                    if captured == cached_capture:
                        return cached_frame
                    cached_capture = captured
                    cached_frame = display.native_ppm(captured, args.rotation)
                    cached_valid = False
                    return cached_frame

                def validate_home(frame):
                    nonlocal cached_valid
                    if frame is cached_frame and cached_valid:
                        return
                    desktop_frame(frame)
                    if frame is cached_frame:
                        cached_valid = True

                def compare_home(first_frame, second_frame):
                    if first_frame == second_frame:
                        return True
                    return guest_clock.compare_home_frames(
                        first_frame, second_frame, systemui_on and clock_on)['content_equal']

                timings['home_settle'] = readiness.settle(observe_home,
                    compare_home, validate_home, drain,
                    prerequisite=prerequisite, startup_deadline=deadline)
                timings['home_settle']['overlaps_input_method'] = prerequisite is not None
                settled_reference = cached_frame

            for phase in PHASES:
                phase_started = time.monotonic()
                if phase == 'home' and args.boot_animation and args.startup_waits == 'fixed':
                    boot_animation.signal(out / 'boot', 'play')
                phase_command = phase
                if phase == 'compositor' and early_home:
                    # Map real Home before checking the root ConfigureNotify
                    # event and the rest of the animation gate.
                    start_home()
                    phase_command = 'compositor-report'
                if phase == 'home' and args.startup_waits == 'ready':
                    if not early_home:
                        start_home()
                    if not overlap_home:
                        settle_home('phases.home/home_settle')
                    phase_command = 'home-report'
                serial.sendall(f"printf '\\nN00_SHELL_BEGIN_{phase}\\n'; sh /tmp/n00-shell-guest.sh {phase_command}; printf '\\nN00_SHELL_PHASE_{phase}_%s\\n' $?\n".encode())
                pattern = rb"(?:^|\n)N00_SHELL_PHASE_" + phase.encode() + rb"_(\d+)\n"
                if args.measure_performance and phase == 'home':
                    probe = performance.FrameProbe(qmp, out / 'startup-probe', drain)
                    timings['home_command_to_reference_frame'] = probe.wait_for(performance.HOME_RGB, phase_started)
                    timings['boot_to_observed_home_seconds'] = time.monotonic() - started
                    timings['startup_scope'] = 'diagnostic launcher; includes its compositor wait and earlier captures, not production cold-start performance'
                if re.search(pattern, (out / 'serial.log').read_bytes().replace(b'\r', b'')) is None:
                    display.wait_serial(serial, process, log,
                        lambda data: re.search(pattern, data) is not None, deadline)
                serial_data = (out / "serial.log").read_bytes().replace(b"\r", b"")
                status = int(re.findall(pattern, serial_data)[-1])
                if args.media_library and phase == 'bootstrap' and status != 0:
                    raise ValueError('original media credentials did not load; inspect the guest serial log')
                if args.media_library and phase == 'final':
                    owners = re.findall(rb'^N00_MEDIA_LIBRARY_READY ([1-9][0-9]*) ([1-9][0-9]*)$', serial_data, re.M)
                    if status != 0 or len(owners) != 1:
                        raise ValueError('original Tracker startup failed; inspect the guest serial log')
                    store_pid, miner_pid = map(int, owners[0])
                    media_info.update(store_pid=store_pid, miner_pid=miner_pid)
                if phase == 'bootstrap' and browser_info['enabled']:
                    if status != 0:
                        raise ValueError('browser setup bootstrap failed')
                    browser.validate_setup(serial_data, browser_info)
                phases[phase] = {"exit": status, "wall_seconds": round(time.monotonic() - phase_started, 3)}
                capture(phase)
                print(f"DIAGNOSTIC: {phase} exit={status}; screenshot: {out / (phase + '.png')}", flush=True)
                if phase == 'home' and args.exercise_startup_input:
                    startup.inject_early_clicks(qmp)
                if phase == "settled" and args.exercise_input:
                    def pointer(x, y, down):
                        x, y = display.surface_point(x, y, args.rotation)
                        width, height = (480, 864) if args.rotation in (90, 270) else (864, 480)
                        qmp.call("input-send-event", {"events": [
                            {"type": "abs", "data": {"axis": "x", "value": round(x * 32767 / (width - 1))}},
                            {"type": "abs", "data": {"axis": "y", "value": round(y * 32767 / (height - 1))}},
                            {"type": "btn", "data": {"button": "left", "down": down}},
                        ]})
                    for step, (start_x, end_x) in enumerate(((700, 200), (200, 700)), 1):
                        pointer(start_x, 240, True)
                        for offset in range(1, 21):
                            time.sleep(0.05)
                            pointer(start_x + (end_x - start_x) * offset / 20, 240, True)
                        pointer(end_x, 240, False)
                        serial.sendall(f"sleep 8; printf '\\nN00_INPUT_SCROLL_{step}\\n'; perl /tmp/n00-shell-x11.pl; printf '\\nN00_INPUT_SCROLL_DONE_{step}\\n'\n".encode())
                        wait_line(f"N00_INPUT_SCROLL_DONE_{step}".encode())
                        capture(f'scroll-{step}')
                        print(f"DIAGNOSTIC: input scroll {step}; screenshot: {out / f'scroll-{step}.png'}", flush=True)
                if phase == "bootstrap" and status:
                    break
                if phase == 'bootstrap' and audio_output:
                    audio_output.info['guest_policy'] = audio.validate_policy(serial_data)
                if phase == 'bootstrap' and edge is not None:
                    orientation_started = time.monotonic()
                    orientation.command(serial, wait_line, 'start', edge, 'startup')
                    pose['startup'] = orientation.validate_provider(
                        orientation.block((out / 'serial.log').read_bytes(), 'startup'), edge, pose['helper_md5'])
                    record_span('service.orientation_start', orientation_started)
                if phase == 'theme' and systemui_on:
                    if early_home:
                        compositor_started = time.monotonic()
                        serial.sendall(b"printf '\\n'; sh /tmp/n00-shell-guest.sh compositor-start; printf '\\nN00_POWER_COMPOSITOR_START_EXIT_%s\\nN00_POWER_COMPOSITOR_START_DONE\\n' $?\n")
                        wait_line(b'N00_POWER_COMPOSITOR_START_DONE')
                        if re.findall(rb'^N00_POWER_COMPOSITOR_START_EXIT_(\d+)$', (out / 'serial.log').read_bytes().replace(b'\r', b''), re.M) != [b'0']:
                            raise ValueError('compositor did not acquire ownership before System UI')
                        record_span('service.compositor_owner_start', compositor_started)
                    systemui_started = time.monotonic()
                    serial.sendall(b"printf '\\nN00_SYSTEMUI_START_BEGIN\\n'; sh /tmp/n00-shell-guest.sh systemui; "
                                   b"printf '\\nN00_SYSTEMUI_START_EXIT_%s\\n' $?; printf '\\nN00_SYSTEMUI_START_DONE\\n'\n")
                    wait_line(b'N00_SYSTEMUI_START_DONE')
                    startup_data = (out / 'serial.log').read_bytes().replace(b'\r', b'')
                    if re.findall(rb'^N00_SYSTEMUI_START_EXIT_(\d+)$', startup_data, re.M) != [b'0']:
                        raise ValueError('original System UI did not start')
                    ui_service['startup'] = systemui.validate_serial(startup_data, minimum_reports=1)
                    record_span('service.systemui_start', systemui_started)
                if phase == 'compositor' and keyboard_on:
                    ime_started = time.monotonic()
                    serial.sendall(b"sh /tmp/n00-shell-guest.sh input-method; printf '\\nN00_IME_START_EXIT_%s\\n' $?; printf '\\nN00_IME_START_DONE\\n'\n")
                    if overlap_home:
                        def input_method_finished():
                            if not serial_line_seen(b'N00_IME_START_DONE'):
                                return False
                            record_span('service.input_method_start', ime_started,
                                        parent='service.home_and_input_method')
                            return True

                        settle_home('service.home_and_input_method', input_method_finished)
                    else:
                        wait_line(b'N00_IME_START_DONE')
                    ime_data = (out/'serial.log').read_bytes().replace(b'\r',b'')
                    if re.findall(rb'^N00_IME_START_EXIT_(\d+)$', ime_data, re.M) != [b'0']:
                        raise ValueError('original input method did not start')
                    keyboard_info['startup'] = keyboard.validate_serial(ime_data, minimum_reports=1)
                    record_span('service.home_and_input_method' if overlap_home
                                else 'service.input_method_start', ime_started)
                if phase == 'compositor' and args.launcher == 'original':
                    launcher_started = time.monotonic()
                    serial.sendall(b"sh /tmp/n00-shell-guest.sh launcher-start; "
                                   b"printf '\\nN00_LAUNCHER_START_EXIT_%s\\nN00_LAUNCHER_START_DONE\\n' $?\n")
                    wait_line(b'N00_LAUNCHER_START_DONE')
                    launcher_data = (out / 'serial.log').read_bytes().replace(b'\r', b'')
                    if re.findall(rb'^N00_LAUNCHER_START_EXIT_(\d+)$', launcher_data, re.M) != [b'0']:
                        raise ValueError('original applauncherd startup failed')
                    launcher_info['startup'] = launcher.validate_start(launcher_data)
                    record_span('service.launcher_start', launcher_started, parent='phases.compositor')
                    print('LAUNCHER: original applauncherd + M booster ready; daemon pid=' +
                          str(launcher_info['startup']['daemon_pid']), flush=True)
            if power_on:
                ui_power.run_phase(serial, wait_line, out, 'settled', power_info)
            launcher_pid = launcher_info.get('startup', {}).get('daemon_pid')
            runtime_validation_started = time.monotonic()
            if systemui_on:
                ui_service['runtime'] = systemui.validate_serial((out / 'serial.log').read_bytes())
            if keyboard_on:
                keyboard_info['runtime'] = keyboard.validate_serial((out/'serial.log').read_bytes())
            if clock_on:
                clock_info['runtime'] = guest_clock.validate_serial(
                    (out / 'serial.log').read_bytes(), clock_snapshot['epoch'], clock_info['timezone_md5'])
            if guard_on:
                guard_info['held'] = startup.validate(startup.collect(serial, wait_line, out),
                                                       exercised=args.exercise_startup_input)
            record_span('validation.runtime_and_input_held', runtime_validation_started)
            if args.exercise_startup_input:
                validate_desktop_serial((out / 'serial.log').read_bytes(), with_input=True)
                host_validator((out / 'qemu-stderr.log').read_bytes(), live=True)
                home_raw, settled_raw = raw_frame('home'), raw_frame('settled')
                desktop_frame(home_raw)
                desktop_frame(settled_raw)
                startup_frames = guest_clock.compare_home_frames(home_raw, settled_raw, systemui_on and clock_on)
                if not startup_frames['content_equal'] or any(item['exit'] for item in phases.values()):
                    raise ValueError('early input changed startup Home')
                guard_info['startup_frames'] = startup_frames
                guard_info['released'] = startup.validate(startup.collect(serial, wait_line, out, release=True),
                                                          released=True, exercised=True)
            if args.exercise_orientation:
                validate_desktop_serial((out / 'serial.log').read_bytes(), with_input=True)
                orientation.run_probe(qmp, serial, wait_line, capture, display, args.rotation)
            if args.exercise_pinyin:
                home = validate_desktop_serial((out / 'serial.log').read_bytes(), with_input=True)
                pinyin_result = {'passed': False, 'launcher': launcher_info,
                    'scope': 'original Notes/Maliit/Sogou Pinyin typing, candidate commit, save and saved text; disposable snapshot'}
                try:
                    pinyin_result['probe'] = chinese.run_probe(qmp, serial, wait_line, capture, display,
                        args.rotation, out, drain)
                    serial_data = (out / 'serial.log').read_bytes()
                    service = keyboard.validate_serial(serial_data, minimum_reports=8)
                    keyboard_info['runtime'] = service
                    pinyin_result['service'] = service
                    frames = {stage: raw_frame('pinyin-' + stage) for stage in chinese.STAGES}
                    pinyin_result['notes'] = chinese.validate_notes(serial_data, home, frames,
                        expected_ime_pid=service['pid'], launcher_mode=args.launcher,
                        launcher_pid=launcher_pid)
                    expected_pids = {
                        'meegotouchhome': home['pids']['meegotouchhome'],
                        'mcompositor': home['pids']['mcompositor'],
                        'mthemedaemon': home['pids']['mthemedaemon'],
                        'sysuid': ui_service['runtime']['pid'],
                        'meego-im-uiserver': service['pid'],
                        'notes': pinyin_result['notes']['notes_pid'],
                    }
                    pinyin_result['state'] = chinese.validate_state(serial_data,
                        expected_pids=expected_pids, require_notes=True)
                    home_frames = guest_clock.compare_home_frames(raw_frame('settled'),
                        raw_frame('pinyin-returned'), systemui_on and clock_on)
                    if not home_frames['content_equal']:
                        raise ValueError('Chinese Pinyin workflow did not restore original Home content')
                    pinyin_result['home_frames'] = home_frames
                    pinyin_result['home_sha256'] = chinese.region_sha(raw_frame('settled'), 'home')
                    if chinese.HOME_SHA and pinyin_result['home_sha256'] != chinese.HOME_SHA:
                        raise ValueError('Chinese Home pixel pin differs')
                    pinyin_result['functional_checks_passed'] = True
                    chinese_info['home_sha256'] = pinyin_result['home_sha256']
                except Exception as error:
                    pinyin_result['error'] = str(error)
                    chinese_info['pinyin_passed'] = False
                    raise
                finally:
                    (out / 'chinese-result.json').write_text(json.dumps(pinyin_result, indent=2) + '\n')
            if args.exercise_keyboard:
                home = validate_desktop_serial((out/'serial.log').read_bytes(), with_input=True)
                keyboard_result = {'passed':False, 'launcher': launcher_info,
                    'scope':'original Notes/Maliit touch input, real saved text and popup repaint; disposable snapshot'}
                try:
                    keyboard_result['timing'] = keyboard.run_probe(qmp, serial, wait_line, capture, display,
                        args.rotation, out, drain, performance)
                    keyboard_info['runtime'] = keyboard.validate_serial((out/'serial.log').read_bytes(), minimum_reports=12)
                    keyboard_result['service'] = keyboard_info
                    keyboard_result['notes'] = keyboard.validate_notes((out/'serial.log').read_bytes(), home,
                        {stage:raw_frame('keyboard-'+stage) for stage in keyboard.STAGES},
                        launcher_mode=args.launcher, launcher_pid=launcher_pid)
                    keyboard_result['resume'] = keyboard.validate_resume(
                        (out/'serial.log').read_bytes(), home,
                        keyboard_result['notes']['notes_pid'], keyboard_result['notes']['window'],
                        launcher_mode=args.launcher, launcher_pid=launcher_pid)
                    home_frames = guest_clock.compare_home_frames(raw_frame('settled'), raw_frame('keyboard-returned'), systemui_on and clock_on)
                    if not home_frames['content_equal']:
                        raise ValueError('Notes did not restore original Home content')
                    keyboard_result['home_frames'] = home_frames
                    keyboard_result['functional_checks_passed'] = True
                    keyboard_result['transitions'] = keyboard.motion.analyze(out)
                    (out/'keyboard-motion-result.json').write_text(json.dumps(keyboard_result['transitions'],indent=2)+'\n')
                    if not keyboard_result['transitions']['passed']:
                        raise ValueError('keyboard show/hide contains unexpected black frames')
                except Exception as error:
                    keyboard_result['error'] = str(error)
                    raise
                finally:
                    (out/'keyboard-result.json').write_text(json.dumps(keyboard_result,indent=2)+'\n')
            if args.exercise_keyboard and args.exercise_transitions and args.launcher == 'original':
                # The original-launcher validators describe one application per
                # launcher audit period.  The Calculator transition exercise
                # therefore starts from an initial launcher state: close the
                # keyboard application and clear only the adapter audit lines
                # recorded for the completed keyboard phase.  applauncherd and
                # its four prewarmed boosters stay running.
                serial.sendall(b"kill $(pidof notes) 2>/dev/null; i=0; "
                               b"while pidof notes >/dev/null 2>&1 && [ $i -lt 100 ]; do sleep 0.1; i=$((i+1)); done; "
                               b": > /tmp/n00-launcher-compat.log; sleep 1; "
                               b"printf '\\nN00_KEYBOARD_APP_STATE %s\\n' \"$(pidof notes 2>/dev/null || echo gone)\"; "
                               b"printf '\\nN00_KEYBOARD_APP_CLOSED\\n'\n")
                wait_line(b'N00_KEYBOARD_APP_CLOSED')
                closed = re.findall(rb'^N00_KEYBOARD_APP_STATE ([^\n]*)$',
                                    (out / 'serial.log').read_bytes().replace(b'\r', b''), re.M)
                if closed != [b'gone']:
                    raise ValueError('keyboard application did not close before the Calculator transition exercise')
                print('KEYBOARD: app closed for the Calculator transition phase', flush=True)
            if args.exercise_calculator:
                validate_desktop_serial((out / 'serial.log').read_bytes(), with_input=True)
                if args.measure_performance:
                    measurements = performance.run_probe(qmp, serial, wait_line, capture, display,
                        args.rotation, out, process, drain, calculator)
                elif args.exercise_transitions:
                    transitions.run_probe(qmp, serial, wait_line, capture, display,
                        args.rotation, out, drain, performance)
                else:
                    calculator.run_probe(qmp, serial, wait_line, capture, display, args.rotation)
                if clock_on:
                    app_clock_phases = tuple(f'calculator-{stage}' for stage in calculator.STAGES)
                    clock_info['runtime'] = guest_clock.validate_serial(
                        (out / 'serial.log').read_bytes(), clock_snapshot['epoch'], clock_info['timezone_md5'],
                        additional_phases=app_clock_phases)
            if args.interactive:
                final_validation_started = time.monotonic()
                guest_result = validate_desktop_serial((out / 'serial.log').read_bytes(), with_input=True)
                host_startup = (systemui.validate_host((out / 'qemu-stderr.log').read_bytes(), live=True, renderer=args.host_renderer) if systemui_on
                                else validate_live_host((out / 'qemu-stderr.log').read_bytes(), renderer=args.host_renderer))
                first_raw, settled_raw = raw_frame('home'), raw_frame('settled')
                first = desktop_frame(first_raw)
                settled = dict(first) if settled_raw == first_raw else desktop_frame(settled_raw)
                home_frames = guest_clock.compare_home_frames(first_raw, settled_raw, systemui_on and clock_on)
                settled_matches_readiness = (settled_reference is None or
                    guest_clock.compare_home_frames(settled_reference, first_raw, systemui_on and clock_on)['content_equal'])
                if not home_frames['content_equal'] or not settled_matches_readiness or any(item['exit'] for item in phases.values()):
                    raise ValueError('native window startup did not reach a stable original Home')
                clock_info['startup_frames'] = home_frames
                if animations_on:
                    animation_info['runtime'] = animations.validate_serial((out / 'serial.log').read_bytes(), animation_info['helper_md5'], require_root_guard=True)
                    if args.compositor_fbo_fix:
                        animation_info['fbo_target_runtime'] = animations.validate_fbo_correction((out / 'serial.log').read_bytes())
                    if handoff_on:
                        animation_info['handoff_runtime'] = animations.validate_handoff((out / 'serial.log').read_bytes())
                if splash_on:
                    splash_info['runtime'] = splash.validate_serial((out / 'serial.log').read_bytes(), splash_info)
                record_span('validation.final_startup', final_validation_started)
                if args.boot_animation:
                    reveal_started = time.monotonic()
                    boot_animation.reveal(out / 'boot', drain)
                    boot_info['desktop_revealed'] = True
                    record_span('boot_animation.reveal', reveal_started)
                if call_info['enabled']:
                    call_simulation.phase(serial, wait_line, out, 'setup', 'setup', call_info, audio_output)
                if lock_control:
                    lock_started = time.monotonic()
                    lock_control.phase(serial, wait_line, 'inspect')
                    record_span('service.lockscreen_inspect', lock_started)
                release_started = time.monotonic()
                guard_info['released'] = startup.validate(startup.collect(serial, wait_line, out, release=True), released=True)
                record_span('input_guard.release', release_started)
                if lock_control:
                    lock_control.enable()
                gconf_session_info = None
                if os.environ.get('HARMATTAN_UI_GCONF_REPORT') == '1':
                    gconf_session_info = chinese.parse_gconf_session(
                        (out / 'serial.log').read_bytes())
                ready = {'state': 'ready', 'scope': 'verified original Home startup with real guest input; no app or physical-input acceptance',
                    'command': command, 'qemu_pid': process.pid, 'controller_pid': os.getpid(),
                    'control_socket': control_path, 'rotation': args.rotation,
                    'surface_size': [480, 864] if args.rotation in (90, 270) else [864, 480],
                    'qemu_sha256': qemu_digest,
                    'runner_sha256': runner_digest,
                    'virtual_orientation': pose,
                    'system_ui': ui_service,
                    'power': power_info,
                    'clock': clock_info,
                    'input_method': keyboard_info,
                    'chinese': chinese_info,
                    'launcher': launcher_info,
                    'gconf_session': gconf_session_info,
                    'audio': audio_output.info if audio_output else {'enabled': False},
                    'media_library': media_info,
                    'call_simulation': call_info,
                    'lockscreen': lock_control.info if lock_control else {'enabled': False},
                    'ca_certificates': ca_info,
                    'app_viewport': app_viewport_info,
                    'browser': browser_info,
                    'compositor_animations': animation_info,
                    'splash': splash_info,
                    'startup_input': guard_info,
                    'boot_animation': boot_info,
                    'storage': {'persistent': profile_session is not None,
                                'profile': str(profile_session.path) if profile_session else None},
                    'guest': guest_result, 'native_frame': settled,
                    'host_startup': host_startup,
                    'startup_wall_seconds': round(time.monotonic() - started, 3)}
                ready.update(startup_waits=args.startup_waits, startup_observations=timings, phases=phases)
                startup_spans_finished = True
                if linux_on:
                    ready.update(host_backend=args.host_backend, host_renderer=args.host_renderer,
                                 transport='QMP stdio; serial private FIFOs',
                                 linux_systemui_polling_budget=args.systemui_attempts)
                (out / 'ready.json').write_text(json.dumps(ready, indent=2) + '\n')
                if not linux_on:
                    (out / 'trackpad-ready').write_text('ready\n')
                print(f'READY: original Home; input enabled. Evidence: {out}', flush=True)
                if not linux_on:
                    gesture_hint = ('Two-finger swipe or left-button drag' if
                                    os.environ.get('N00_COCOA_TRACKPAD') != 'off' else 'Left-button drag')
                    print(gesture_hint + ' to scroll; close QEMU or Ctrl-C to stop. ' +
                          ('Saved files persist in the private profile.' if profile_session else 'Snapshot writes are discarded.'), flush=True)
                # Keep serial/QMP pipes drained while Cocoa owns user interaction.
                # This is the launcher lifecycle, not a background monitoring task.
                def interrupt(signum, frame):
                    raise KeyboardInterrupt
                previous_term = signal.signal(signal.SIGTERM, interrupt)
                def quit_guest():
                    nonlocal profile_synced, deadline
                    deadline = time.monotonic() + 40
                    if lock_control:
                        lock_control.close()
                    if call_info['enabled']:
                        call_simulation.phase(serial, wait_line, out, 'stop', 'shutdown', call_info)
                    if power_on:
                        ui_power.run_phase(serial, wait_line, out, "stop", power_info)
                    qmp.deadline = time.monotonic() + 40
                    if args.compositor_fbo_fix:
                        serial.sendall(b"printf '\\n'; sh /tmp/n00-shell-guest.sh compositor-report; printf '\\nN00_FBO_FINAL_EXIT_%s\\nN00_FBO_FINAL_DONE\\n' $?\n")
                        wait_line(b'N00_FBO_FINAL_DONE')
                        serial_data = (out / 'serial.log').read_bytes()
                        if b'N00_FBO_FINAL_EXIT_0' not in serial_data.replace(b'\r', b'').splitlines():
                            raise ValueError('final compositor FBO report failed')
                        animation_info['fbo_target_runtime'] = animations.validate_fbo_correction(serial_data)
                    if args.chinese:
                        serial.sendall(b"sh /tmp/n00-shell-guest.sh chinese-cleanup; printf '\\nN00_CHINESE_CLEANUP_EXIT_%s\\nN00_CHINESE_CLEANUP_DONE\\n' $?\n")
                        wait_line(b'N00_CHINESE_CLEANUP_DONE')
                        cleanup_lines = (out / 'serial.log').read_bytes().replace(b'\r', b'').splitlines()
                        if [line for line in cleanup_lines if line.startswith(b'N00_CHINESE_CLEANUP_EXIT_')] != [b'N00_CHINESE_CLEANUP_EXIT_0']:
                            raise ValueError('Chinese GConf session path cleanup failed')
                    if profile_session:
                        storage.sync_guest(serial, process, log, display)
                        profile_synced = True
                        qmp.call('stop')
                    qmp.call('quit')
                    process.wait(timeout=10)
                try:
                    if args.lockscreen_test:
                        deadline = qmp.deadline = time.monotonic() + 180
                        lockscreen.run_probe(lock_control, qmp, serial, wait_line, capture, drain, calculator, display, guest_result)
                    if args.call_simulation_test:
                        deadline = qmp.deadline = time.monotonic() + 360
                        if args.call_lockscreen:
                            call_simulation.run_locked_probe(lock_control, qmp, serial, wait_line, capture, drain, out, call_info, audio_output)
                        else:
                            call_simulation.run_probe(qmp, serial, wait_line, capture, drain, out, call_info, audio_output)
                    elif call_info['enabled'] and not args.exit_on_ready:
                        if args.call_lockscreen:
                            lock_control.phase(serial, wait_line, 'press')
                        drain(3)
                        call_simulation.phase(serial, wait_line, out, 'incoming', 'initial-incoming', call_info)
                    if args.exit_on_ready:
                        quit_guest()
                    if live_bridge:
                        def validate_live_session():
                            host_validator((out / 'qemu-stderr.log').read_bytes(), live=True)
                            validate_desktop_serial((out / 'serial.log').read_bytes(), with_input=True)
                        live_bridge.run(qmp, drain, deadline, validate_live_session)
                        quit_guest()
                    while process.poll() is None:
                        if lock_control and lock_control.pending():
                            deadline = qmp.deadline = time.monotonic() + 30
                            state = lock_control.consume(serial, wait_line)
                            print('Lock screen: ' + ('standby clock' if state['low_power'] else 'swipe to unlock'), flush=True)
                        if audio_output:
                            audio_output.check()
                        if profile_session and storage.shutdown_requested(shutdown_request):
                            quit_guest()
                            break
                        readable, _, _ = select.select([serial, process.stdout], [], [], .1 if lock_control else 1)
                        for source in readable:
                            chunk = os.read(source.fileno(), 65536)
                            if source is serial and chunk:
                                log.write(chunk); log.flush()
                except KeyboardInterrupt:
                    if process.poll() is None:
                        quit_guest()
                    process.wait(timeout=10)
                finally:
                    signal.signal(signal.SIGTERM, previous_term)
                if profile_session:
                    profile_session.finish(synced=profile_synced, exit_code=process.returncode)
                (out / 'interactive-exit.json').write_text(json.dumps({
                    'state': 'exited', 'qemu_exit': process.returncode,
                    'wall_seconds': round(time.monotonic() - started, 3),
                    'scope': 'interactive lifecycle only; inspect logs for application/GLES failures'}, indent=2) + '\n')
                if process.returncode != 0:
                    raise RuntimeError(f'interactive QEMU exited with {process.returncode}')
                if args.exit_on_ready or live_bridge:
                    if live_bridge:
                        validate_desktop_serial((out / 'serial.log').read_bytes(), with_input=True)
                    host_data = (out / 'qemu-stderr.log').read_bytes()
                    final_host = (call_simulation.validate_host(host_data, host_validator) if call_info['enabled']
                                  else host_validator(host_data))
                    if lock_control and args.lockscreen_test:
                        lock_control.info.update(passed=True, host=final_host, qemu_exit=process.returncode)
                        (out / 'lockscreen-result.json').write_text(json.dumps(lock_control.info, indent=2) + '\n')
                    if call_info['enabled']:
                        call_info['host'] = final_host
                        call_info['passed'] = bool(args.call_simulation_test and call_info.get('stopped'))
                        (out / 'call-simulation-result.json').write_text(json.dumps(call_info, indent=2) + '\n')
                    (out / 'startup-result.json').write_text(json.dumps({
                        'passed': True, 'startup_waits': args.startup_waits,
                        'startup_wall_seconds': ready['startup_wall_seconds'],
                        'startup_observations': ready['startup_observations'],
                        'host': final_host, 'qemu_exit': process.returncode,
                        'storage': {'persistent': profile_session is not None,
                                    'state': profile_session.state['state'] if profile_session else None,
                                    'guest_synced': profile_synced},
                        'compositor_fbo_correction': animation_info.get('fbo_target_runtime', {'enabled': False}),
                        'scope': 'bounded interactive startup gates and clean exit; no physical input or display latency'},
                        indent=2) + '\n')
                    if live_bridge:
                        live_bridge.finish(passed=True, qemu_exit=process.returncode, host=final_host)
                    print(f'PASS: bounded original Home startup; evidence: {out}', flush=True)
                return
            if power_on:
                ui_power.run_phase(serial, wait_line, out, 'final', power_info)
                ui_power.run_phase(serial, wait_line, out, 'stop', power_info)
            # quit joins bridge workers; process presence above is not UI acceptance.
            qmp.call("quit")
            process.wait(timeout=5)
            host = (out / "qemu-stderr.log").read_bytes()
            if systemui_on:
                minimum = 3 + (6 if args.exercise_calculator else 0) + (len(orientation.STAGES) if args.exercise_orientation else 0)
                ui_service['runtime'] = systemui.validate_serial((out / 'serial.log').read_bytes(), minimum_reports=minimum)
            if animations_on:
                animation_info['runtime'] = animations.validate_serial((out / 'serial.log').read_bytes(), animation_info['helper_md5'],
                    minimum_reports=3 + (6 if args.exercise_calculator else 0), require_root_guard=True)
                if args.compositor_fbo_fix:
                    animation_info['fbo_target_runtime'] = animations.validate_fbo_correction((out / 'serial.log').read_bytes())
                if args.exercise_keyboard:
                    animation_info['input_handoff_runtime'] = animations.validate_input_handoff((out/'serial.log').read_bytes())
                if handoff_on:
                    animation_info['handoff_runtime'] = animations.validate_handoff((out / 'serial.log').read_bytes(),
                        minimum=4 if args.exercise_transitions else 1)
            failures = sorted(set(match.decode() for match in re.findall(rb"N00_GLES unsupported/invalid[^\n]+", host)))
            result = {"scope": "diagnostic only; no desktop or input acceptance", "phases": phases,
                "rotation": args.rotation,
                "surface_size": [480, 864] if args.rotation in (90, 270) else [864, 480],
                "unsupported_calls": failures, "qemu_exit": process.returncode, "command": command,
                "qemu_sha256": qemu_digest,
                "guest_sha256": hashlib.sha256(guest).hexdigest(),
                "inspector_sha256": hashlib.sha256(inspector).hexdigest(),
                "runner_sha256": runner_digest,
                "virtual_orientation": pose,
                "system_ui": ui_service,
                "power": power_info,
                "clock": clock_info,
                "input_method": keyboard_info,
                "chinese": chinese_info,
                "launcher": launcher_info,
                "audio": audio_output.info if audio_output else {"enabled": False},
                "media_library": media_info,
                "ca_certificates": ca_info,
                "browser": browser_info,
                "compositor_animations": animation_info,
                "splash": splash_info,
                "startup_input": guard_info,
                "startup_waits": args.startup_waits,
                "startup_observations": timings,
                "idle_profile": os.environ.get('HARMATTAN_UI_IDLE_PROFILE', 'unspecified'),
                "total_wall_seconds": round(time.monotonic() - started, 3)}
            (out / "diagnostic.json").write_text(json.dumps(result, indent=2) + "\n")
            if pinyin_result is not None:
                pinyin_result = chinese.finalize_result(
                    pinyin_result, qemu_exit=process.returncode, phases=phases,
                    host_data=host, host_validator=host_validator)
                chinese_info['pinyin_passed'] = bool(pinyin_result['passed'])
                (out / 'chinese-result.json').write_text(json.dumps(pinyin_result, indent=2) + '\n')
                (out / "diagnostic.json").write_text(json.dumps(result, indent=2) + "\n")
                if pinyin_result['passed']:
                    print('PASS: Chinese session, original fonts and Sogou Pinyin; evidence: ' + str(out), flush=True)
                else:
                    raise SystemExit(2)
            if args.exercise_orientation:
                pose_result = {**result, 'scope': 'original Calendar follows virtual pose and returns Home; not full sensor or application acceptance',
                               'pose_checks_passed': False, 'frame_checks_passed': False,
                               'functional_checks_passed': False, 'host_graphics_clean': False, 'passed': False}
                try:
                    data = (out / 'serial.log').read_bytes()
                    home = validate_desktop_serial(data, with_input=True)
                    pose_result['calendar'] = orientation.validate_serial(data, home, pose['helper_md5'])
                    pose_result['pose_checks_passed'] = True
                except ValueError as error:
                    pose_result['pose_error'] = str(error)
                try:
                    initial = raw_frame('settled')
                    images = {tag: raw_frame(f'orientation-{tag}') for tag in orientation.STAGES}
                    # Preserve exact differences/hashes on failure as well as
                    # success. Evidence never changes the strict acceptance.
                    pose_result['frame_diagnostics'] = orientation.describe_frames(initial, images)
                    pose_result['frames'] = orientation.validate_frames(initial, images)
                    pose_result['frame_checks_passed'] = True
                except ValueError as error:
                    pose_result['frame_error'] = str(error)
                try:
                    pose_result['host'] = host_validator(host) if systemui_on else calculator.inspect_host(host, host_validator)
                    pose_result['host_graphics_clean'] = pose_result['host']['clean']
                except ValueError as error:
                    pose_result['host_error'] = str(error)
                pose_result['functional_checks_passed'] = (pose_result['pose_checks_passed'] and pose_result['frame_checks_passed']
                    and process.returncode == 0 and not any(item['exit'] for item in phases.values()))
                pose_result['passed'] = pose_result['functional_checks_passed'] and pose_result['host_graphics_clean']
                (out / 'orientation-result.json').write_text(json.dumps(pose_result, indent=2) + '\n')
                print(f'ORIENTATION: functional={pose_result["functional_checks_passed"]}; host_clean={pose_result["host_graphics_clean"]}', flush=True)
            if args.exercise_calculator:
                app_result = {**result, 'scope': 'original Calculator tap, 2+3=5, two edge returns and same-instance resume; no general app/performance acceptance',
                              'calculator_probe_sha256': calculator_digest,
                              'functional_checks_passed': False, 'host_graphics_clean': False, 'passed': False}
                if args.measure_performance:
                    app_result.update(scope='bounded CPU and first observed guest framebuffer with strict Calculator functional checks; no FPS/native-window latency acceptance',
                        performance_probe_sha256=performance_digest, startup_timings=timings, measurements=measurements)
                try:
                    serial_data = (out / 'serial.log').read_bytes()
                    home = validate_desktop_serial(serial_data, with_input=True)
                    app_result['guest'] = calculator.validate_serial(serial_data, home,
                        launcher_mode=args.launcher, launcher_pid=launcher_pid)
                    if splash_on:
                        splash_info['runtime'] = splash.validate_serial(serial_data, splash_info,
                            application_pid=app_result['guest']['pid'], minimum_reports=8)
                        splash_info['compositor_repairs'] = splash.validate_repairs(serial_data)
                    dynamic_statusbar = systemui_on and clock_on
                    app_result['frames'] = calculator.validate_frames(
                        raw_frame('settled'),
                        {stage: raw_frame(f'calculator-{stage}') for stage in calculator.STAGES},
                        allow_statusbar_change=dynamic_statusbar,
                        expect_statusbar_change=(dynamic_statusbar and clock_info['runtime']['minute_changed_after_home']))
                    app_result['functional_checks_passed'] = process.returncode == 0 and not any(item['exit'] for item in phases.values())
                    app_result['host'] = host_validator(host) if systemui_on else calculator.inspect_host(host, host_validator)
                    app_result['host_graphics_clean'] = app_result['host']['clean']
                    app_result['passed'] = app_result['functional_checks_passed'] and app_result['host_graphics_clean']
                except ValueError as error:
                    app_result['error'] = str(error)
                    raise
                finally:
                    (out / 'application-result.json').write_text(json.dumps(app_result, indent=2) + '\n')
                label = 'PASS' if app_result['passed'] else 'PARTIAL'
                print(f'{label}: Calculator functional={app_result["functional_checks_passed"]}; '
                      f'host_clean={app_result["host_graphics_clean"]}; evidence: {out}', flush=True)
                if not app_result['passed']:
                    raise SystemExit(2)
                if args.exercise_transitions:
                    motion = transitions.analyze(out, display, args.rotation)
                    motion.update(functional_checks_passed=app_result['functional_checks_passed'],
                                  host_graphics_clean=app_result['host_graphics_clean'],
                                  compositor_animations=animation_info,
                                  observer_sha256=hashlib.sha256(Path(transitions.__file__).read_bytes()).hexdigest())
                    motion['passed'] = (app_result['passed'] and motion['motion_frames_present']
                                        and motion['black_flash_eliminated_in_samples'])
                    (out / 'transition-result.json').write_text(json.dumps(motion, indent=2) + '\n')
                    print(f'MOTION: intermediate_frames={motion["motion_frames_present"]}; '
                          f'black_free={motion["black_flash_eliminated_in_samples"]}; evidence: {out}', flush=True)
                    if not motion['passed']:
                        raise SystemExit(2)
                    if args.exercise_keyboard:
                        keyboard_result.update(host_graphics_clean=app_result['host_graphics_clean'],
                                               transitions_passed=motion['passed'], passed=True)
                        (out/'keyboard-result.json').write_text(json.dumps(keyboard_result,indent=2)+'\n')
                        print('PASS: original keyboard, Notes, Calculator transitions and GPU', flush=True)
            if args.exercise_orientation and not pose_result['passed']:
                raise SystemExit(2)
            if args.verify_desktop or args.verify_input:
                serial_data = (out / "serial.log").read_bytes()
                guest_result = validate_desktop_serial(serial_data, with_input=args.verify_input)
                host_result = host_validator(host)
                first_raw, settled_raw = raw_frame('home'), raw_frame('settled')
                first = desktop_frame(first_raw)
                settled = dict(first) if settled_raw == first_raw else desktop_frame(settled_raw)
                home_frames = guest_clock.compare_home_frames(first_raw, settled_raw, systemui_on and clock_on)
                settled_matches_readiness = (settled_reference is None or
                    guest_clock.compare_home_frames(settled_reference, first_raw, systemui_on and clock_on)['content_equal'])
                if not home_frames['content_equal'] or not settled_matches_readiness or process.returncode != 0 or any(item["exit"] for item in phases.values()):
                    raise ValueError("desktop did not remain stable or QEMU did not exit normally")
                clock_info['startup_frames'] = home_frames
                result.update(passed=True, scope="first original Home rendering only; raster theme path; no input/app/performance acceptance",
                              guest=guest_result, host=host_result, frame=settled)
                if args.verify_input:
                    result.update(scope='original Home single-touch scrolling and exact restoration; no app/portrait/performance acceptance',
                                  scroll=validate_scroll(serial_data, guest_result,
                                      raw_frame('settled'), raw_frame('scroll-1'), raw_frame('scroll-2')))
                    if args.rotation:
                        result['scope'] = 'original Home scrolling and exact restoration with rotated display/input; no app/performance acceptance'
                (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
                label = 'original Home single-touch scroll and exact restoration' if args.verify_input else 'original Home window and stable desktop rendering, no input'
                print(f"PASS: {label}; evidence: {out}", flush=True)
    except BaseException as error:
        if live_bridge and live_bridge.state['state'] != 'cancelled':
            live_bridge.finish(passed=False, error=f'{type(error).__name__}: {error}')
        if lock_control:
            lock_control.info.update(passed=False, failure=f'{type(error).__name__}: {error}')
            (out / 'lockscreen-result.json').write_text(json.dumps(lock_control.info, indent=2) + '\n')
        if call_info['enabled']:
            call_info['passed'] = False
            call_info['failure'] = f'{type(error).__name__}: {error}'
            (out / 'call-simulation-result.json').write_text(json.dumps(call_info, indent=2) + '\n')
        raise
    finally:
        if live_bridge:
            live_bridge.stop_startup_heartbeat()
        if lock_control:
            lock_control.close()
        serial.close()
        if child:
            child.close()
        if process is not None:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait(timeout=5)
            process.stdin.close(); process.stdout.close()
        if profile_session:
            profile_session.close()
        if audio_output:
            audio_output.close()


if __name__ == "__main__":
    main()
