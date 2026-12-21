"""Synthetic unit tests for the opt-in original PR1.3 launcher evidence gate.

These tests exercise the pure parsing/validation logic in arm64-launcher.py and
the launcher_mode='original' additions in the Calculator, keyboard and Chinese
validators.  They build synthetic serial fixtures only: no guest, QEMU, build
script or host helper runs here.
"""
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock


SCRIPTS = Path(__file__).resolve().parents[1]


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


LAUNCHER = load('launcher_gate', 'arm64-launcher.py')
CALC = load('calculator_launcher_gate', 'smoke-arm64-calculator.py')
KEYBOARD = load('keyboard_launcher_gate', 'arm64-keyboard.py')
CHINESE = load('chinese_launcher_gate', 'arm64-chinese.py')

EXPECTED_COMPONENTS = {
    '/usr/bin/applauncherd': '19d0f7727b04bc448de3540082888be3',
    '/usr/bin/applauncherd.bin': '31de2c9687cac555611d4d22092f4bce',
    '/usr/bin/invoker': 'f9c75ad7bc5f22c1841260aa26834299',
    '/usr/bin/single-instance': 'acbf81d7f95c9c6c96b5aafba099a0d8',
    '/usr/lib/applauncherd/libapplauncherd.so': '081995efe8f0169263f598a10a837e2f',
    '/usr/lib/applauncherd/libmbooster.so': 'b60712d869869662e211ff25a4e202f7',
    '/usr/lib/applauncherd/libebooster.so': '38cc63e12ebc3dfedb09ee9ff6d1b514',
    '/usr/lib/applauncherd/libqtbooster.so': 'cde57ee0b48e233d3493f26460fb74e9',
    '/usr/lib/applauncherd/libqdeclarativebooster.so': '00ccb6b4f7be59665f27f7912b0a20b5',
    '/usr/bin/calc': 'b59070fbc46bf164750a2d3f4960d068',
    '/usr/bin/notes': '59a2e909cacfdcedf2423a85913724bd',
}

DAEMON_PID = 500
BOOSTER_PIDS = {'m': 501, 'e': 502, 'q': 503, 'd': 504}
INVOKER_PID = 510
RESUME_INVOKER_PID = 520
REOPEN_INVOKER_PID = 521
APP_PID = 600
HOME_PID = 163

CALC_HOME = {'home_window': '00800002', 'wm_window': '00400017',
             'pids': {'meegotouchhome': HOME_PID}}
NOTES_HOME = {'home_window': '00000010', 'pids': {'meegotouchhome': HOME_PID}}

HOME_CLASS_HEX = b'meegotouchhome\0Meegotouchhome\0'.hex()
CALC_CLASS_HEX = b'calc\0Calc\0'.hex()
NOTES_CLASS_HEX = b'notes\0Notes\0'.hex()
STATE_END = b'\nN00_LAUNCHER_STATE_END'


def as_bytes(value):
    return value.encode() if isinstance(value, str) else value


def map_line(path, perms='r-xp', start=0x7f00000000, inode=100):
    return f'{start:x}-{start + 0x1000:x} {perms} 00000000 08:02 {inode} {path}'


def daemon_maps():
    return [map_line('/usr/bin/applauncherd.bin'),
            map_line('/usr/lib/applauncherd/libapplauncherd.so'),
            map_line('/usr/bin/single-instance')]


def booster_maps(role):
    maps = [map_line('/usr/bin/applauncherd.bin'),
            map_line('/usr/lib/applauncherd/' + LAUNCHER.BOOSTERS[role])]
    if role == 'm':
        maps += [map_line('/usr/lib/libQtCore.so.4.8.0'),
                 map_line('/usr/lib/libQtGui.so.4.8.0')]
    return maps


def app_maps(app):
    return [map_line(LAUNCHER.APPS[app]),
            map_line('/usr/lib/applauncherd/libmbooster.so'),
            map_line('/usr/lib/applauncherd/libapplauncherd.so')]


def process_block(role, pid, *, name, exe, md5, ppid, maps=(), state='S (sleeping)',
                  uid=29999, gid=29999):
    lines = [f'N00_LAUNCHER_PROCESS_BEGIN role={role} pid={pid}',
             f'Name:\t{name}', f'State:\t{state}', f'Tgid:\t{pid}', f'Pid:\t{pid}',
             f'PPid:\t{ppid}', 'TracerPid:\t0',
             'Uid:\t' + '\t'.join([str(uid)] * 4),
             'Gid:\t' + '\t'.join([str(gid)] * 4),
             f'N00_LAUNCHER_EXE {exe}', f'{md5}  /proc/{pid}/exe']
    lines += list(maps)
    lines.append('N00_LAUNCHER_PROCESS_END')
    return lines


def state_block(app=None, *, daemon_pid=DAEMON_PID, app_pid=APP_PID,
                invoker_pid=INVOKER_PID, boosters=('m', 'e', 'q', 'd'),
                compat=None, include_daemon=True, include_invoker=None,
                invoker_pids=None):
    lines = ['N00_LAUNCHER_STATE_BEGIN', 'N00_LAUNCHER_MODE original']
    lines += [f'{digest}  {path}' for path, digest in LAUNCHER.COMPONENTS.items()]
    lines += [f'N00_LAUNCHER_SOCKET {path}' for path in LAUNCHER.SOCKETS]
    lines += [f'N00_LAUNCHER_DESKTOP {path} {exec_line}'
              for path, exec_line in LAUNCHER.DESKTOP_EXEC.items()]
    if include_daemon:
        lines += process_block('daemon', daemon_pid, name='applauncherd',
                               exe=LAUNCHER.DAEMON_EXE, md5=LAUNCHER.APPLAUNCHERD_MD5,
                               ppid=1, maps=daemon_maps())
    for role in boosters:
        lines += process_block(role, BOOSTER_PIDS[role], name='booster-' + role,
                               exe=LAUNCHER.DAEMON_EXE, md5=LAUNCHER.APPLAUNCHERD_MD5,
                               ppid=daemon_pid, maps=booster_maps(role))
    if include_invoker is None:
        include_invoker = app is not None
    if invoker_pids is None:
        invoker_pids = [invoker_pid] if include_invoker else []
    elif not include_invoker:
        invoker_pids = []
    for pid in invoker_pids:
        lines += process_block('invoker', pid, name='invoker',
                               exe=LAUNCHER.INVOKER_EXE, md5=LAUNCHER.INVOKER_MD5,
                               ppid=1, maps=[map_line(LAUNCHER.INVOKER_EXE)])
    if app is not None:
        lines += process_block('app-' + app, app_pid, name=app,
                               exe=LAUNCHER.DAEMON_EXE, md5=LAUNCHER.APPLAUNCHERD_MD5,
                               ppid=daemon_pid, maps=app_maps(app))
    if compat is None:
        compat = ([] if app is None else
                  [f'N00_LAUNCHER_COMPAT event=invoker value={invoker_pid}',
                   f'N00_LAUNCHER_COMPAT event=app name={app} value={app_pid}'])
    lines += list(compat)
    lines.append('N00_LAUNCHER_STATE_END')
    return '\n'.join(lines).encode()


def initial_state(**kwargs):
    return state_block(None, **kwargs)


def calc_state(**kwargs):
    return state_block('calc', **kwargs)


def notes_state(**kwargs):
    return state_block('notes', **kwargs)


def state_inner(block):
    prefix = b'N00_LAUNCHER_STATE_BEGIN\n'
    suffix = b'\nN00_LAUNCHER_STATE_END'
    assert block.startswith(prefix) and block.endswith(suffix), block[:80]
    return block[len(prefix):-len(suffix)]


def append_state_lines(state, *lines):
    assert state.endswith(STATE_END), state[-60:]
    flattened = []
    for line in lines:
        if isinstance(line, (list, tuple)):
            flattened.extend(line)
        else:
            flattened.append(line)
    body = b'\n'.join(as_bytes(line) for line in flattened)
    return state[:-len(STATE_END)] + b'\n' + body + STATE_END


def mutate_between(data, begin, end, old, new, count=1):
    begin, end = as_bytes(begin), as_bytes(end)
    old, new = as_bytes(old), as_bytes(new)
    start = data.index(begin)
    stop = data.index(end, start)
    segment = data[start:stop]
    if old not in segment:
        raise AssertionError('mutation target absent: %r' % (old,))
    return data[:start] + segment.replace(old, new, count) + data[stop:]


def mutate_process(state, role, old, new):
    old, new = as_bytes(old), as_bytes(new)
    begin = f'N00_LAUNCHER_PROCESS_BEGIN role={role} '.encode()
    end = b'\nN00_LAUNCHER_PROCESS_END'
    start = state.index(begin)
    # Include the newline that terminates the final line of the process block
    # so removing the last map line does not need special-casing.
    stop = state.index(end, start) + 1
    segment = state[start:stop]
    if old not in segment:
        raise AssertionError('process mutation target absent: %r' % (old,))
    return state[:start] + segment.replace(old, new, 1) + state[stop:]


def remove_launcher_state(data, begin, end):
    start = data.index(begin)
    stop = data.index(end, start)
    segment = data[start:stop]
    cleaned = re.sub(rb'\n?N00_LAUNCHER_STATE_BEGIN\n.*?\nN00_LAUNCHER_STATE_END', b'',
                     segment, flags=re.S)
    if cleaned == segment:
        raise AssertionError('no launcher state block inside segment')
    return data[:start] + cleaned + data[stop:]


def plant_state_after(data, marker, state):
    marker = as_bytes(marker)
    return data.replace(marker, marker + state + b'\n', 1)


# --- synthetic Calculator observations -------------------------------------

def calc_stage(stage, *, launcher_mode='original', state=None, app_pid=APP_PID,
               state_app_pid=None, ppid=None, exe_md5=None, active=None,
               invoker_md5=None, include_state=None):
    if include_state is None:
        include_state = launcher_mode == 'original'
    calc_window = '00a00002'
    foreground = CALC_HOME['home_window'] if stage in ('before', 'returned', 'final') else calc_window
    active = active or foreground
    clients = ('00800002' if stage == 'before' else
               '00a00002,00800002' if foreground == '00800002' else '00800002,00a00002')
    lines = [f'N00_CALC_BEGIN_{stage}', f'{CALC.CALC_MD5}  /usr/bin/calc']
    if launcher_mode == 'original':
        lines.append(f'{invoker_md5 or LAUNCHER.INVOKER_MD5}  /usr/bin/invoker')
    else:
        lines.append('# HARMATTAN_QEMU_DIRECT_INVOKER')
    lines += [f'N00_X11_WM check={CALC_HOME["wm_window"]} self={CALC_HOME["wm_window"]}',
              f'N00_X11_COMPOSITOR owner={CALC_HOME["wm_window"]}',
              f'N00_X11_ACTIVE id={active}',
              f'N00_X11_CLIENTS {clients}',
              f'N00_X11_WINDOW id={CALC_HOME["home_window"]} map=2 geometry=864x480+0+0 '
              f'pid={HOME_PID} class={HOME_CLASS_HEX}']
    if stage == 'before':
        lines.append('N00_CALCULATOR_PROCESS absent')
    else:
        if ppid is None:
            ppid = DAEMON_PID if launcher_mode == 'original' else 1
        if exe_md5 is None:
            exe_md5 = (LAUNCHER.APPLAUNCHERD_MD5 if launcher_mode == 'original'
                       else CALC.CALC_MD5)
        lines += [f'N00_CALCULATOR_PROCESS {app_pid}',
                  'Name:\tcalc', 'State:\tS (sleeping)',
                  f'Tgid:\t{app_pid}', f'Pid:\t{app_pid}', f'PPid:\t{ppid}', 'TracerPid:\t0',
                  'Uid:\t29999\t29999\t29999\t29999',
                  'Gid:\t29999\t29999\t29999\t29999',
                  '/usr/bin/calc', f'{exe_md5}  /proc/{app_pid}/exe',
                  f'N00_X11_WINDOW id={calc_window} map=2 geometry=864x480+0+0 '
                  f'pid={app_pid} class={CALC_CLASS_HEX}']
    lines.append('N00_X11_INSPECT_OK')
    if include_state:
        if state is None:
            if stage == 'before':
                state = initial_state()
            elif stage in ('reopened', 'final'):
                state_pid = state_app_pid if state_app_pid is not None else app_pid
                # The single-instance activation invoker exits after raising
                # the existing window; its digest-bearing event stays in the
                # cumulative audit log and the boosted PID is unchanged.
                state = calc_state(
                    app_pid=state_pid,
                    compat=[invoker_event(INVOKER_PID), app_event('calc', state_pid),
                            invoker_event(REOPEN_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
            else:
                state = calc_state(app_pid=(state_app_pid if state_app_pid is not None
                                            else app_pid))
        lines.append(state.decode())
    lines += [f'N00_CALC_EXIT_{stage}_0', '', f'N00_CALC_DONE_{stage}']
    return ('\n'.join(lines) + '\n').encode()


def calc_serial(states=None, **kwargs):
    states = states or {}
    parts = []
    for stage in CALC.STAGES:
        stage_kwargs = dict(kwargs)
        stage_kwargs.update(states.get(stage, {}))
        parts.append(calc_stage(stage, **stage_kwargs))
    return b''.join(parts)


def calc_segment(stage):
    return (f'N00_CALC_BEGIN_{stage}\n'.encode(), f'N00_CALC_DONE_{stage}\n'.encode())


# --- synthetic keyboard/chinese Notes observations -------------------------

def keyboard_stage(stage, *, launcher_mode='original', state=None, pid=APP_PID,
                   state_app_pid=None, ppid=None, exe_md5=None, active=None,
                   binary_md5=None, include_state=None):
    if include_state is None:
        include_state = launcher_mode == 'original'
    saved = stage in ('saved', 'again', 'returned')
    active = active or ('00000010' if stage == 'returned' else '00000020')
    if ppid is None:
        ppid = DAEMON_PID if launcher_mode == 'original' else 1
    if exe_md5 is None:
        exe_md5 = (LAUNCHER.APPLAUNCHERD_MD5 if launcher_mode == 'original'
                   else KEYBOARD.NOTES_MD5)
    binary_md5 = binary_md5 or KEYBOARD.NOTES_MD5
    lines = [f'N00_KEYBOARD_BEGIN_{stage}', f'N00_NOTES_PID {pid}',
             'Name:\tnotes', 'State:\tS (sleeping)',
             f'Tgid:\t{pid}', f'Pid:\t{pid}', f'PPid:\t{ppid}', 'TracerPid:\t0',
             'Uid:\t29999\t29999\t29999\t29999',
             f'{binary_md5}  /usr/bin/notes', f'{exe_md5}  /proc/{pid}/exe',
             'QT_IM_MODULE=MInputContext', 'N00_NOTES_INPUT_CONTEXT_MAPPED',
             f'N00_X11_ACTIVE id={active}',
             'N00_X11_CLIENTS ' + ('00000020,00000010' if stage == 'returned'
                                    else '00000010,00000020'),
             f'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 '
             f'pid={pid} class={NOTES_CLASS_HEX}']
    if saved:
        lines.append('N00_NOTES_TEXT_HEX 51656D75')
    lines.append(f'N00_NOTES_COUNT {int(saved)}')
    if include_state:
        if state is None:
            state = notes_state(app_pid=(state_app_pid if state_app_pid is not None
                                         else pid))
        lines.append(state.decode())
    lines += ['N00_X11_INSPECT_OK', f'N00_KEYBOARD_EXIT_{stage}_0', f'N00_KEYBOARD_DONE_{stage}']
    return ('\n'.join(lines) + '\n').encode()


def keyboard_serial(states=None, **kwargs):
    states = states or {}
    parts = []
    for stage in KEYBOARD.STAGES:
        stage_kwargs = dict(kwargs)
        stage_kwargs.update(states.get(stage, {}))
        parts.append(keyboard_stage(stage, **stage_kwargs))
    return b''.join(parts)


def keyboard_segment(stage):
    return (f'N00_KEYBOARD_BEGIN_{stage}\n'.encode(),
            f'N00_KEYBOARD_DONE_{stage}\n'.encode())


def keyboard_resume_stage(*, launcher_mode='original', state=None, pid=APP_PID,
                          ppid=None, active='00000020', mapped=None, text=True,
                          exit_code=0, include_state=None, binary_md5=None,
                          exe_md5=None, clients=None):
    if include_state is None:
        include_state = launcher_mode == 'original'
    if ppid is None:
        ppid = DAEMON_PID if launcher_mode == 'original' else 1
    if exe_md5 is None:
        exe_md5 = (LAUNCHER.APPLAUNCHERD_MD5 if launcher_mode == 'original'
                   else KEYBOARD.NOTES_MD5)
    binary_md5 = binary_md5 or KEYBOARD.NOTES_MD5
    if mapped is None:
        mapped = [('00000020', 2)]
    windows = []
    for item in mapped:
        window, map_state = item[0], item[1]
        geometry = item[2] if len(item) > 2 else '864x480+0+0'
        windows.append(f'N00_X11_WINDOW id={window} map={map_state} '
                       f'geometry={geometry} pid={pid} class={NOTES_CLASS_HEX}')
    if clients is None:
        clients = ','.join(['00000010'] + list(
            dict.fromkeys(item[0] for item in mapped if item[1] == 2)))
    lines = ['N00_RESUME_BEGIN', f'N00_NOTES_PID {pid}',
             'Name:\tnotes', 'State:\tS (sleeping)',
             f'Tgid:\t{pid}', f'Pid:\t{pid}', f'PPid:\t{ppid}', 'TracerPid:\t0',
             'Uid:\t29999\t29999\t29999\t29999',
             f'{binary_md5}  /usr/bin/notes', f'{exe_md5}  /proc/{pid}/exe',
             'QT_IM_MODULE=MInputContext', 'N00_NOTES_INPUT_CONTEXT_MAPPED',
             f'N00_X11_ACTIVE id={active}', f'N00_X11_CLIENTS {clients}']
    lines += windows
    if text:
        lines.append('N00_NOTES_TEXT_HEX 51656D75')
    lines.append(f'N00_NOTES_COUNT {int(text)}')
    if include_state:
        if state is None:
            state = notes_state(
                app_pid=pid, invoker_pids=[INVOKER_PID, RESUME_INVOKER_PID],
                compat=[invoker_event(INVOKER_PID), app_event('notes', pid),
                        invoker_event(RESUME_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
        lines.append(state.decode())
    lines += ['N00_X11_INSPECT_OK', f'N00_RESUME_EXIT_{exit_code}', 'N00_RESUME_DONE']
    return ('\n'.join(lines) + '\n').encode()


def chinese_stage(stage, *, launcher_mode='original', state=None, pid=APP_PID,
                  state_app_pid=None, ppid=None, exe_md5=None, active=None,
                  binary_md5=None, include_state=None):
    if include_state is None:
        include_state = launcher_mode == 'original'
    saved = stage in ('saved', 'returned')
    active = active or ('00000010' if stage == 'returned' else '00000020')
    if ppid is None:
        ppid = DAEMON_PID if launcher_mode == 'original' else 1
    if exe_md5 is None:
        exe_md5 = (LAUNCHER.APPLAUNCHERD_MD5 if launcher_mode == 'original'
                   else KEYBOARD.NOTES_MD5)
    binary_md5 = binary_md5 or KEYBOARD.NOTES_MD5
    lines = [f'N00_KEYBOARD_BEGIN_{stage}', f'N00_NOTES_PID {pid}',
             'Name:\tnotes', 'State:\tS (sleeping)',
             f'Tgid:\t{pid}', f'Pid:\t{pid}', f'PPid:\t{ppid}', 'TracerPid:\t0',
             'Uid:\t29999\t29999\t29999\t29999',
             f'{binary_md5}  /usr/bin/notes', f'{exe_md5}  /proc/{pid}/exe',
             'QT_IM_MODULE=MInputContext', 'N00_NOTES_INPUT_CONTEXT_MAPPED',
             f'N00_X11_ACTIVE id={active}',
             'N00_X11_CLIENTS ' + ('00000020,00000010' if stage == 'returned'
                                    else '00000010,00000020'),
             f'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 '
             f'pid={pid} class={NOTES_CLASS_HEX}']
    if saved:
        lines.append(f'N00_NOTES_TEXT_HEX {CHINESE.PINYIN_HEX}')
    lines.append(f'N00_NOTES_COUNT {int(saved)}')
    if include_state:
        if state is None:
            state = notes_state(app_pid=(state_app_pid if state_app_pid is not None
                                         else pid))
        lines.append(state.decode())
    lines += ['N00_X11_INSPECT_OK', f'N00_KEYBOARD_EXIT_{stage}_0', f'N00_KEYBOARD_DONE_{stage}']
    return ('\n'.join(lines) + '\n').encode()


def chinese_serial(states=None, **kwargs):
    states = states or {}
    parts = []
    for stage in CHINESE.STAGES:
        stage_kwargs = dict(kwargs)
        stage_kwargs.update(states.get(stage, {}))
        parts.append(chinese_stage(stage, **stage_kwargs))
    return b''.join(parts)


def keyboard_frames():
    header = b'P6\n864 480\n255\n'
    output = {}
    for stage in KEYBOARD.STAGES:
        pixels = bytearray(b'\xff' * (864 * 480 * 3))
        color = 40 if stage == 'symbols' else 0
        if stage in ('editor', 'typed', 'deleted', 'symbols', 'again'):
            for y in range(480):
                start = (y * 864 + 550) * 3
                pixels[start:(y + 1) * 864 * 3] = bytes([color]) * ((864 - 550) * 3)
        output[stage] = header + bytes(pixels)
    return output


def chinese_frames():
    output = {}
    for index, stage in enumerate(CHINESE.STAGES):
        value = 20 + index * 15
        output[stage] = b'P6\n864 480\n255\n' + bytes([value]) * (864 * 480 * 3)
    return output


def invoker_event(pid=INVOKER_PID, md5=None):
    line = f'N00_LAUNCHER_COMPAT event=invoker value={pid}'
    if md5 is not None:
        line += f' exe_md5={md5}'
    return line


def app_event(app='calc', pid=APP_PID):
    return f'N00_LAUNCHER_COMPAT event=app name={app} value={pid}'


class LauncherConstantsTests(unittest.TestCase):
    def test_component_and_process_constants_are_pinned(self):
        self.assertEqual(LAUNCHER.COMPONENTS, EXPECTED_COMPONENTS)
        self.assertEqual(len(LAUNCHER.COMPONENTS), 11)
        self.assertEqual(LAUNCHER.APPLAUNCHERD_MD5,
                         EXPECTED_COMPONENTS['/usr/bin/applauncherd.bin'])
        self.assertEqual(LAUNCHER.INVOKER_MD5, EXPECTED_COMPONENTS['/usr/bin/invoker'])
        self.assertEqual(LAUNCHER.DAEMON_EXE, '/usr/bin/applauncherd.bin')
        self.assertEqual(LAUNCHER.INVOKER_EXE, '/usr/bin/invoker')
        self.assertEqual(LAUNCHER.SOCKETS,
                         ('/tmp/boostm', '/tmp/boostq', '/tmp/booste', '/tmp/boostd'))
        self.assertEqual(LAUNCHER.BOOSTERS,
                         {'m': 'libmbooster.so', 'e': 'libebooster.so',
                          'q': 'libqtbooster.so', 'd': 'libqdeclarativebooster.so'})
        self.assertEqual(LAUNCHER.APPS, {'calc': '/usr/bin/calc', 'notes': '/usr/bin/notes'})
        self.assertEqual(LAUNCHER.USER_UID, 29999)
        self.assertEqual(CALC.CALC_MD5, EXPECTED_COMPONENTS['/usr/bin/calc'])
        self.assertEqual(KEYBOARD.NOTES_MD5, EXPECTED_COMPONENTS['/usr/bin/notes'])
        for path, digest in EXPECTED_COMPONENTS.items():
            with self.subTest(path=path):
                self.assertTrue(path.startswith('/'))
                self.assertIsInstance(digest, str)
                self.assertRegex(digest, r'^[0-9a-f]{32}$')

    def test_desktop_exec_entries_dispatch_through_the_original_invoker(self):
        self.assertEqual(set(LAUNCHER.DESKTOP_EXEC), {
            '/usr/share/applications/calc.desktop',
            '/usr/share/applications/notes.desktop',
            '/usr/share/dbus-1/services/com.nokia.calc.service',
            '/usr/share/dbus-1/services/com.nokia.notes.service'})
        for path, line in LAUNCHER.DESKTOP_EXEC.items():
            with self.subTest(path=path):
                self.assertTrue(line.startswith('Exec=/usr/bin/invoker '))
                app = 'calc' if 'calc' in path else 'notes'
                self.assertIn(f'--type=m /usr/bin/{app}', line)
                self.assertIn('-local-theme', line)
                self.assertNotIn('-graphicssystem', line)

    def test_prewarmed_mapplication_is_reused_through_the_environment(self):
        # MComponentCache treats -graphicssystem as an extra parameter and would
        # replace the prewarmed MApplication (losing its QtDBus dispatch and
        # input context); the raster choice must come from the environment.
        script = (SCRIPTS / 'launcher-guest.sh').read_text()
        self.assertIn('QT_GRAPHICSSYSTEM=raster M_FORCE_LOCAL_THEME=1 /usr/bin/applauncherd',
                      script)
        self.assertNotIn('-graphicssystem raster|', script)
        self.assertIn("! grep -q -- '-graphicssystem' \"$launcher_exec_file\"", script)

    def test_launcher_adapter_forces_local_theme_for_the_cached_mtheme(self):
        # MComponentData::reinit() parses -local-theme but does not apply the
        # theme service to the prewarmed MTheme; the adapter maps the ARM
        # default RemoteTheme to LocalTheme at construction.
        source = (SCRIPTS / 'launcher-compat-guest.c').read_text()
        self.assertIn('_ZN6MThemeC1ERK7QStringS2_NS_12ThemeServiceE', source)
        self.assertIn('_ZN6MThemeC2ERK7QStringS2_NS_12ThemeServiceE', source)
        self.assertIn('if (service == 1) service = 2;', source)

    def test_prepare_hashes_payloads_without_running_the_builder(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            adapter = work / 'launcher-guest' / 'n00-launcher-compat.so'
            adapter.parent.mkdir()
            adapter.write_bytes(b'\x7fELF synthetic adapter')
            with mock.patch.dict(os.environ, {
                    'HARMATTAN_PORT_WORKSPACE': str(work),
                    'HARMATTAN_PREBUILT_HELPERS': ''}), \
                 mock.patch.object(LAUNCHER.subprocess, 'run') as run:
                payloads, metadata = LAUNCHER.prepare()
            run.assert_called_once_with(['sh', str(SCRIPTS / 'build-launcher-compat.sh')],
                                        check=True)
        self.assertEqual(set(payloads), {'launcher-guest.sh', 'n00-launcher-compat.so'})
        self.assertIsInstance(payloads['launcher-guest.sh'], bytes)
        self.assertIsInstance(payloads['n00-launcher-compat.so'], bytes)
        self.assertEqual(payloads['launcher-guest.sh'],
                         (SCRIPTS / 'launcher-guest.sh').read_bytes())
        self.assertEqual(payloads['n00-launcher-compat.so'], b'\x7fELF synthetic adapter')
        self.assertEqual(metadata['mode'], 'original')
        self.assertEqual(metadata['components_md5'], EXPECTED_COMPONENTS)
        self.assertIsNot(metadata['components_md5'], LAUNCHER.COMPONENTS)
        self.assertEqual(metadata['payload_sha256'], {
            'launcher-guest.sh': hashlib.sha256(payloads['launcher-guest.sh']).hexdigest(),
            'n00-launcher-compat.so':
                hashlib.sha256(payloads['n00-launcher-compat.so']).hexdigest()})
        self.assertIn('Calculator and Notes only', metadata['scope'])
        self.assertIn('original invoker/applauncherd/M booster', metadata['scope'])

    def test_prepare_prefers_the_prebuilt_helper_workspace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace, prebuilt = root / 'workspace', root / 'prebuilt'
            for base, content in ((workspace, b'workspace'), (prebuilt, b'prebuilt')):
                (base / 'launcher-guest').mkdir(parents=True)
                (base / 'launcher-guest' / 'n00-launcher-compat.so').write_bytes(content)
            with mock.patch.dict(os.environ, {
                    'HARMATTAN_PORT_WORKSPACE': str(workspace),
                    'HARMATTAN_PREBUILT_HELPERS': str(prebuilt)}), \
                 mock.patch.object(LAUNCHER.subprocess, 'run'):
                payloads, metadata = LAUNCHER.prepare()
            self.assertEqual(payloads['n00-launcher-compat.so'], b'prebuilt')
            self.assertEqual(metadata['payload_sha256']['n00-launcher-compat.so'],
                             hashlib.sha256(b'prebuilt').hexdigest())


class LauncherStateBlockParsingTests(unittest.TestCase):
    def test_state_blocks_extract_one_or_more_blocks_and_normalize_crlf(self):
        first, second = initial_state(), calc_state()
        data = b'prefix\n' + first + b'\nmiddle\n' + second + b'\nsuffix\n'
        self.assertEqual(LAUNCHER.state_blocks(data),
                         [state_inner(first), state_inner(second)])
        crlf = first.replace(b'\n', b'\r\n')
        self.assertEqual(LAUNCHER.state_blocks(crlf), [state_inner(first)])

    def test_state_blocks_reject_unbalanced_or_malformed_markers(self):
        begin = b'N00_LAUNCHER_STATE_BEGIN'
        end = b'N00_LAUNCHER_STATE_END'
        for data in (begin + b'\nfoo\n', b'foo\n' + end):
            with self.subTest(data=data[:60]), self.assertRaisesRegex(ValueError, 'unbalanced'):
                LAUNCHER.state_blocks(data)
        for data in (begin + b'\n' + end + b'\n',
                     begin + b'\n' + begin + b'\nx\n' + end + b'\n' + end):
            with self.subTest(data=data[:80]):
                with self.assertRaisesRegex(ValueError, 'malformed'):
                    LAUNCHER.state_blocks(data)

    def test_parse_state_reads_components_sockets_desktops_processes_and_compat(self):
        parsed = LAUNCHER.parse_state(initial_state())
        # The digest map also captures the per-process /proc/<pid>/exe lines;
        # pinned components must all be present and unmodified.
        pinned = {path: digest for path, digest in parsed['md5'].items()
                  if not path.startswith('/proc/')}
        self.assertEqual(pinned, EXPECTED_COMPONENTS)
        for proc in parsed['processes']:
            self.assertEqual(parsed['md5']['/proc/%d/exe' % proc['pid']], proc['md5'])
        self.assertEqual(parsed['sockets'], set(LAUNCHER.SOCKETS))
        self.assertEqual(parsed['desktops'], LAUNCHER.DESKTOP_EXEC)
        self.assertEqual(parsed['compat'], [])
        self.assertEqual([proc['role'] for proc in parsed['processes']],
                         ['daemon', 'm', 'e', 'q', 'd'])
        daemon = parsed['processes'][0]
        self.assertEqual(daemon['pid'], DAEMON_PID)
        self.assertEqual(daemon['ppid'], 1)
        self.assertEqual(daemon['name'], 'applauncherd')
        self.assertEqual(daemon['state'], 'S')
        self.assertEqual(daemon['exe'], LAUNCHER.DAEMON_EXE)
        self.assertEqual(daemon['md5'], LAUNCHER.APPLAUNCHERD_MD5)
        self.assertIn(('r-xp', '/usr/bin/single-instance'), daemon['maps'])
        self.assertIn(('r-xp', '/usr/lib/applauncherd/libapplauncherd.so'), daemon['maps'])

        app_parsed = LAUNCHER.parse_state(calc_state())
        self.assertEqual([proc['role'] for proc in app_parsed['processes']],
                         ['daemon', 'm', 'e', 'q', 'd', 'invoker', 'app-calc'])
        self.assertEqual(app_parsed['compat'], [
            {'event': 'invoker', 'name': None, 'value': INVOKER_PID},
            {'event': 'app', 'name': 'calc', 'value': APP_PID}])
        self.assertEqual(LAUNCHER.parse_state(state_inner(calc_state())), app_parsed)

    def test_parse_state_rejects_duplicate_component_socket_desktop_or_mode_evidence(self):
        base = initial_state()
        calc_line = f'{LAUNCHER.COMPONENTS["/usr/bin/calc"]}  /usr/bin/calc\n'.encode()
        with self.assertRaisesRegex(ValueError, 'duplicate launcher component digest'):
            LAUNCHER.parse_state(base.replace(calc_line, calc_line * 2, 1))
        with self.assertRaisesRegex(ValueError, 'duplicate launcher socket evidence'):
            LAUNCHER.parse_state(append_state_lines(base, 'N00_LAUNCHER_SOCKET /tmp/boostm'))
        desktop = (f'N00_LAUNCHER_DESKTOP /usr/share/applications/calc.desktop '
                   f'{LAUNCHER.DESKTOP_EXEC["/usr/share/applications/calc.desktop"]}')
        with self.assertRaisesRegex(ValueError, 'duplicate or malformed launcher Exec'):
            LAUNCHER.parse_state(append_state_lines(base, desktop))
        with self.assertRaisesRegex(ValueError, 'duplicate or malformed launcher Exec'):
            LAUNCHER.parse_state(append_state_lines(
                base, 'N00_LAUNCHER_DESKTOP relative/calc.desktop Exec=/bin/true'))
        with self.assertRaisesRegex(ValueError, 'missing or ambiguous launcher evidence'):
            LAUNCHER.parse_state(base.replace(
                b'N00_LAUNCHER_MODE original\n', b'N00_LAUNCHER_MODE original\n' * 2, 1))
        for bad in (base.replace(b'N00_LAUNCHER_MODE original\n', b'', 1),
                    base.replace(b'N00_LAUNCHER_MODE original', b'N00_LAUNCHER_MODE direct')):
            with self.subTest(bad=bad[:40]), self.assertRaises(ValueError):
                LAUNCHER.parse_state(bad)

    def test_parse_state_rejects_missing_or_duplicate_process_identity_evidence(self):
        base = initial_state()
        daemon = 'daemon'
        with self.assertRaisesRegex(ValueError, 'missing or ambiguous launcher evidence'):
            LAUNCHER.parse_state(mutate_process(
                base, daemon, f'N00_LAUNCHER_EXE {LAUNCHER.DAEMON_EXE}\n', ''))
        with self.assertRaisesRegex(ValueError, 'missing or ambiguous launcher evidence'):
            LAUNCHER.parse_state(mutate_process(
                base, daemon, f'N00_LAUNCHER_EXE {LAUNCHER.DAEMON_EXE}\n',
                f'N00_LAUNCHER_EXE {LAUNCHER.DAEMON_EXE}\n' * 2))
        exe_hash = f'{LAUNCHER.APPLAUNCHERD_MD5}  /proc/{DAEMON_PID}/exe\n'
        with self.assertRaisesRegex(ValueError, 'missing or ambiguous launcher evidence'):
            LAUNCHER.parse_state(mutate_process(base, daemon, exe_hash, ''))

    def test_parse_state_rejects_malformed_process_markers_compat_and_status(self):
        base = initial_state()
        with self.assertRaisesRegex(ValueError, 'malformed launcher process evidence'):
            LAUNCHER.parse_state(append_state_lines(base, 'N00_LAUNCHER_PROCESS_END'))
        with self.assertRaisesRegex(ValueError, 'malformed launcher process evidence'):
            LAUNCHER.parse_state(append_state_lines(
                base, 'N00_LAUNCHER_PROCESS_BEGIN role=other pid=999'))
        with self.assertRaisesRegex(ValueError, 'malformed launcher process evidence'):
            LAUNCHER.parse_state(append_state_lines(
                base, 'N00_LAUNCHER_PROCESS_BEGIN role=other pid=abc',
                'N00_LAUNCHER_PROCESS_END'))
        with self.assertRaisesRegex(ValueError, 'malformed launcher process evidence'):
            LAUNCHER.parse_state(base.replace(
                b'N00_LAUNCHER_PROCESS_BEGIN role=daemon pid=500\n',
                b'N00_LAUNCHER_PROCESS_START role=daemon pid=500\n', 1))
        for event in ('N00_LAUNCHER_COMPAT event=Invoker value=1',
                      'N00_LAUNCHER_COMPAT event=app name=calc value=abc',
                      'N00_LAUNCHER_COMPAT event=app name=calc',
                      'N00_LAUNCHER_COMPAT event=app name=calc value=1 extra'):
            with self.subTest(event=event):
                with self.assertRaisesRegex(ValueError, 'malformed launcher adapter audit'):
                    LAUNCHER.parse_state(append_state_lines(base, event))

        # Status PID/Tgid mismatch, wrong UID/GID, TracerPid, missing lines.
        good_uid = 'Uid:\t29999\t29999\t29999\t29999'
        good_gid = 'Gid:\t29999\t29999\t29999\t29999'
        cases = [
            (f'Pid:\t{DAEMON_PID}', f'Pid:\t{DAEMON_PID + 1}', 'PID mismatch'),
            (f'Tgid:\t{DAEMON_PID}', f'Tgid:\t{DAEMON_PID + 1}', 'PID mismatch'),
            (good_uid, 'Uid:\t0\t29999\t29999\t29999', 'wrong UID'),
            (good_uid, 'Uid:\t29999\t29999\t29999\t0', 'wrong UID'),
            (good_gid, 'Gid:\t29999\t29999\t29999\t0', 'wrong GID'),
            ('TracerPid:\t0', 'TracerPid:\t55', 'status is missing or malformed'),
            (good_gid + '\n', '', 'status is missing or malformed'),
        ]
        for old, new, message in cases:
            with self.subTest(old=old, new=new):
                mutated = mutate_process(base, 'daemon', old, new)
                with self.assertRaisesRegex(ValueError, message):
                    LAUNCHER.parse_state(mutated)

    def test_strip_state_removes_only_launcher_blocks(self):
        data = (b'header\n' + initial_state() + b'\nN00_LEGACY identity\n' +
                calc_state() + b'\ntrailer\n')
        stripped = LAUNCHER.strip_state(data)
        self.assertNotIn(b'N00_LAUNCHER_STATE_BEGIN', stripped)
        self.assertNotIn(b'N00_LAUNCHER_STATE_END', stripped)
        self.assertNotIn(b'N00_LAUNCHER_COMPAT', stripped)
        self.assertIn(b'N00_LEGACY identity', stripped)
        self.assertTrue(stripped.startswith(b'header\n'))
        self.assertTrue(stripped.endswith(b'trailer\n'))
        self.assertEqual(LAUNCHER.strip_state(b'legacy\n'), b'legacy\n')
        self.assertEqual(LAUNCHER.strip_state(b'a\r\nb\r\n'), b'a\nb\n')
        at_start = LAUNCHER.strip_state(initial_state() + b'\nlegacy\n')
        self.assertNotIn(b'N00_LAUNCHER_STATE_BEGIN', at_start)
        self.assertIn(b'legacy', at_start)
        at_end = LAUNCHER.strip_state(b'legacy\n' + initial_state())
        self.assertNotIn(b'N00_LAUNCHER_STATE_BEGIN', at_end)
        self.assertIn(b'legacy', at_end)

    def test_strip_state_rejects_unbalanced_or_malformed_evidence(self):
        for data, message in (
                (b'N00_LAUNCHER_STATE_BEGIN\nx\n', 'unbalanced'),
                (b'N00_LAUNCHER_STATE_END\n', 'unbalanced'),
                (b'N00_LAUNCHER_STATE_BEGIN\nN00_LAUNCHER_STATE_END\n', 'malformed')):
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, message):
                LAUNCHER.strip_state(data)


class LauncherValidateStateTests(unittest.TestCase):
    def test_initial_state_summary(self):
        result = LAUNCHER.validate_state(initial_state(), initial=True)
        self.assertEqual(result['daemon_pid'], DAEMON_PID)
        self.assertEqual(result['boosters'], BOOSTER_PIDS)
        self.assertEqual(result['applications'], {})
        self.assertEqual(result['invokers'], [])
        self.assertEqual(result['compat_events'], 0)
        self.assertEqual(result['components_verified'], len(EXPECTED_COMPONENTS))
        self.assertEqual(result['sockets'], sorted(LAUNCHER.SOCKETS))
        self.assertEqual(result['desktops'], sorted(LAUNCHER.DESKTOP_EXEC))
        self.assertNotIn('app', result)
        # Without initial=True and without an app argument only the generic
        # launcher identity is checked and the same summary is returned.
        self.assertEqual(LAUNCHER.validate_state(initial_state()), result)

    def test_app_state_summary_reports_boosted_app_and_mappings(self):
        for app in ('calc', 'notes'):
            with self.subTest(app=app):
                result = LAUNCHER.validate_state(
                    state_block(app), app=app, app_pid=APP_PID,
                    home_pid=HOME_PID, daemon_pid=DAEMON_PID)
                self.assertEqual(result['daemon_pid'], DAEMON_PID)
                self.assertEqual(result['applications'], {app: APP_PID})
                self.assertEqual(result['invokers'], [INVOKER_PID])
                self.assertEqual(result['compat_events'], 2)
                self.assertEqual(result['app'], {
                    'pid': APP_PID, 'ppid': DAEMON_PID, 'uid': 29999,
                    'exe': LAUNCHER.DAEMON_EXE,
                    'exe_md5': LAUNCHER.APPLAUNCHERD_MD5,
                    'app_module': LAUNCHER.APPS[app],
                    'app_module_rx': ['r-xp'],
                    'mbooster_rx': ['r-xp'],
                    'launcherd_library_rx': ['r-xp']})

    def test_each_pinned_component_missing_or_changed_is_rejected(self):
        base = initial_state()
        for path, digest in EXPECTED_COMPONENTS.items():
            line = f'{digest}  {path}\n'.encode()
            with self.subTest(path=path, case='missing'):
                self.assertIn(line, base)
                with self.assertRaisesRegex(ValueError, 'launcher component digest mismatch'):
                    LAUNCHER.validate_state(base.replace(line, b'', 1), initial=True)
            with self.subTest(path=path, case='changed'):
                changed = base.replace(line, f'{"0" * 32}  {path}\n'.encode(), 1)
                with self.assertRaisesRegex(ValueError, 'launcher component digest mismatch'):
                    LAUNCHER.validate_state(changed, initial=True)

    def test_sockets_and_desktop_exec_entries_must_match_exactly(self):
        base = initial_state()
        for socket in LAUNCHER.SOCKETS:
            line = f'N00_LAUNCHER_SOCKET {socket}\n'.encode()
            with self.subTest(socket=socket):
                with self.assertRaisesRegex(ValueError, 'sockets are incomplete'):
                    LAUNCHER.validate_state(base.replace(line, b'', 1), initial=True)
        with self.assertRaisesRegex(ValueError, 'sockets are incomplete'):
            LAUNCHER.validate_state(
                append_state_lines(base, 'N00_LAUNCHER_SOCKET /tmp/booste2'), initial=True)
        for path, exec_line in LAUNCHER.DESKTOP_EXEC.items():
            line = f'N00_LAUNCHER_DESKTOP {path} {exec_line}\n'.encode()
            with self.subTest(desktop=path, case='missing'):
                with self.assertRaisesRegex(ValueError, 'desktop entries lack'):
                    LAUNCHER.validate_state(base.replace(line, b'', 1), initial=True)
            with self.subTest(desktop=path, case='changed'):
                changed = base.replace(
                    line, f'N00_LAUNCHER_DESKTOP {path} {exec_line.replace("-local-theme", "")}\n'.encode(), 1)
                with self.assertRaisesRegex(ValueError, 'desktop entries lack'):
                    LAUNCHER.validate_state(changed, initial=True)
        with self.assertRaisesRegex(ValueError, 'desktop entries lack'):
            LAUNCHER.validate_state(
                append_state_lines(base, 'N00_LAUNCHER_DESKTOP /usr/share/applications/x.desktop Exec=/bin/true'),
                initial=True)

    def test_daemon_identity_ownership_and_required_maps(self):
        base = initial_state()
        with self.assertRaisesRegex(ValueError, 'expected exactly one original applauncherd'):
            LAUNCHER.validate_state(state_block(None, include_daemon=False), initial=True)
        second = process_block('daemon', DAEMON_PID + 9, name='applauncherd',
                               exe=LAUNCHER.DAEMON_EXE, md5=LAUNCHER.APPLAUNCHERD_MD5,
                               ppid=1, maps=daemon_maps())
        with self.assertRaisesRegex(ValueError, 'expected exactly one original applauncherd'):
            LAUNCHER.validate_state(append_state_lines(base, second), initial=True)
        with self.assertRaisesRegex(ValueError, 'applauncherd executable identity mismatch'):
            LAUNCHER.validate_state(mutate_process(
                base, 'daemon', f'N00_LAUNCHER_EXE {LAUNCHER.DAEMON_EXE}',
                'N00_LAUNCHER_EXE /usr/bin/calc'), initial=True)
        with self.assertRaisesRegex(ValueError, 'applauncherd executable identity mismatch'):
            LAUNCHER.validate_state(mutate_process(
                base, 'daemon', f'{LAUNCHER.APPLAUNCHERD_MD5}  /proc/{DAEMON_PID}/exe',
                f'{"0" * 32}  /proc/{DAEMON_PID}/exe'), initial=True)
        with self.assertRaisesRegex(ValueError, 'applauncherd is not running'):
            LAUNCHER.validate_state(mutate_process(
                base, 'daemon', 'State:\tS (sleeping)', 'State:\tD (disk sleep)'), initial=True)
        with self.assertRaisesRegex(ValueError, 'applauncherd PID changed'):
            LAUNCHER.validate_state(base, initial=True, daemon_pid=DAEMON_PID + 1)

        lib = '/usr/lib/applauncherd/libapplauncherd.so'
        with self.assertRaisesRegex(ValueError, 'daemon library missing'):
            LAUNCHER.validate_state(mutate_process(
                base, 'daemon', map_line(lib) + '\n', ''), initial=True)
        with self.assertRaisesRegex(ValueError, 'daemon library missing'):
            LAUNCHER.validate_state(mutate_process(
                base, 'daemon', map_line(lib), map_line(lib, perms='r--p')),
                initial=True)
        with self.assertRaisesRegex(ValueError, 'original single-instance plugin missing'):
            LAUNCHER.validate_state(mutate_process(
                base, 'daemon', map_line('/usr/bin/single-instance') + '\n', ''),
                initial=True)

    def test_boosters_required_by_stage_and_identity(self):
        roles = ('m', 'e', 'q', 'd')
        for missing in roles:
            with self.subTest(missing=missing):
                state = initial_state(boosters=tuple(role for role in roles if role != missing))
                with self.assertRaisesRegex(ValueError,
                                            'missing original booster process: ' + missing):
                    LAUNCHER.validate_state(state, initial=True)
        # The M booster may exit after prewarm; the other boosters may not.
        no_m = state_block('calc', boosters=('e', 'q', 'd'))
        result = LAUNCHER.validate_state(no_m, app='calc', app_pid=APP_PID)
        self.assertEqual(result['boosters'], {'e': BOOSTER_PIDS['e'],
                                              'q': BOOSTER_PIDS['q'],
                                              'd': BOOSTER_PIDS['d']})
        for missing in ('e', 'q', 'd'):
            with self.subTest(app_missing=missing):
                state = state_block('calc', boosters=tuple(role for role in roles if role != missing))
                with self.assertRaisesRegex(ValueError,
                                            'missing original booster process: ' + missing):
                    LAUNCHER.validate_state(state, app='calc', app_pid=APP_PID)

        base = initial_state()
        with self.assertRaisesRegex(ValueError, 'm booster executable identity mismatch'):
            LAUNCHER.validate_state(mutate_process(
                base, 'm', f'N00_LAUNCHER_EXE {LAUNCHER.DAEMON_EXE}',
                'N00_LAUNCHER_EXE /usr/bin/calc'), initial=True)
        with self.assertRaisesRegex(ValueError, 'e booster executable identity mismatch'):
            LAUNCHER.validate_state(mutate_process(
                base, 'e', f'{LAUNCHER.APPLAUNCHERD_MD5}  /proc/{BOOSTER_PIDS["e"]}/exe',
                f'{"0" * 32}  /proc/{BOOSTER_PIDS["e"]}/exe'), initial=True)
        with self.assertRaisesRegex(ValueError, 'q booster is not owned by applauncherd'):
            LAUNCHER.validate_state(mutate_process(
                base, 'q', f'PPid:\t{DAEMON_PID}', 'PPid:\t1'), initial=True)
        d_module = '/usr/lib/applauncherd/' + LAUNCHER.BOOSTERS['d']
        with self.assertRaisesRegex(ValueError, 'd booster module missing'):
            LAUNCHER.validate_state(mutate_process(
                base, 'd', map_line(d_module) + '\n', ''), initial=True)
        with self.assertRaisesRegex(ValueError, 'q booster module missing'):
            LAUNCHER.validate_state(mutate_process(
                base, 'q', map_line('/usr/lib/applauncherd/' + LAUNCHER.BOOSTERS['q']),
                map_line('/usr/lib/applauncherd/' + LAUNCHER.BOOSTERS['q'], perms='r--p')),
                initial=True)

    def test_m_booster_qt_prewarm_is_required(self):
        base = initial_state()
        core = map_line('/usr/lib/libQtCore.so.4.8.0')
        gui = map_line('/usr/lib/libQtGui.so.4.8.0')
        with self.assertRaisesRegex(ValueError, 'M booster QtCore prewarm missing'):
            LAUNCHER.validate_state(mutate_process(base, 'm', core + '\n', ''), initial=True)
        with self.assertRaisesRegex(ValueError, 'M booster QtGui prewarm missing'):
            LAUNCHER.validate_state(mutate_process(base, 'm', gui + '\n', ''), initial=True)
        wrong_prefix = map_line('/usr/lib/libQtCore.so.5.0.0')
        with self.assertRaisesRegex(ValueError, 'M booster QtCore prewarm missing'):
            LAUNCHER.validate_state(mutate_process(base, 'm', core, wrong_prefix), initial=True)
        # Prewarm requires a mapping with the pinned prefix, not execute rights.
        result = LAUNCHER.validate_state(mutate_process(
            base, 'm', core, map_line('/usr/lib/libQtCore.so.4.8.0', perms='r--p')),
            initial=True)
        self.assertEqual(result['boosters']['m'], BOOSTER_PIDS['m'])

    def test_app_process_set_ownership_and_identity(self):
        with self.assertRaisesRegex(ValueError, 'application already running before the Home tap'):
            LAUNCHER.validate_state(calc_state(), initial=True)
        compat_only = initial_state(compat=[invoker_event()])
        with self.assertRaisesRegex(ValueError, 'unexpected launcher adapter event before app launch'):
            LAUNCHER.validate_state(compat_only, initial=True)
        with self.assertRaisesRegex(ValueError, 'unexpected boosted application process set'):
            LAUNCHER.validate_state(
                initial_state(include_invoker=True, compat=[invoker_event()]),
                app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError, 'unexpected boosted application process set'):
            LAUNCHER.validate_state(notes_state(), app='calc', app_pid=APP_PID)
        both = append_state_lines(calc_state(), process_block(
            'app-notes', APP_PID + 1, name='notes', exe=LAUNCHER.DAEMON_EXE,
            md5=LAUNCHER.APPLAUNCHERD_MD5, ppid=DAEMON_PID, maps=app_maps('notes')))
        with self.assertRaisesRegex(ValueError, 'unexpected boosted application process set'):
            LAUNCHER.validate_state(both, app='calc', app_pid=APP_PID)

        base = calc_state()
        for bad_ppid in (1, HOME_PID, DAEMON_PID + 1):
            with self.subTest(ppid=bad_ppid):
                with self.assertRaisesRegex(ValueError,
                                            'boosted application is not owned by applauncherd'):
                    LAUNCHER.validate_state(
                        mutate_process(base, 'app-calc', f'PPid:\t{DAEMON_PID}',
                                       f'PPid:\t{bad_ppid}'),
                        app='calc', app_pid=APP_PID, home_pid=HOME_PID)
        with self.assertRaisesRegex(ValueError, 'boosted application PID differs from the inspector'):
            LAUNCHER.validate_state(base, app='calc', app_pid=APP_PID + 1)
        with self.assertRaisesRegex(ValueError, 'boosted application executable is not applauncherd.bin'):
            LAUNCHER.validate_state(mutate_process(
                base, 'app-calc', f'N00_LAUNCHER_EXE {LAUNCHER.DAEMON_EXE}',
                'N00_LAUNCHER_EXE /usr/bin/calc'), app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError, 'boosted application executable is not applauncherd.bin'):
            LAUNCHER.validate_state(mutate_process(
                base, 'app-calc', f'{LAUNCHER.APPLAUNCHERD_MD5}  /proc/{APP_PID}/exe',
                f'{"0" * 32}  /proc/{APP_PID}/exe'), app='calc', app_pid=APP_PID)

    def test_app_module_and_library_mappings_are_required(self):
        base = calc_state()
        app_module = map_line(LAUNCHER.APPS['calc'])
        mbooster = map_line('/usr/lib/applauncherd/libmbooster.so')
        launcherd = map_line('/usr/lib/applauncherd/libapplauncherd.so')
        with self.assertRaisesRegex(ValueError, 'boosted app module missing: /usr/bin/calc'):
            LAUNCHER.validate_state(mutate_process(base, 'app-calc', app_module + '\n', ''),
                                    app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError, 'boosted app module missing: /usr/bin/calc'):
            LAUNCHER.validate_state(mutate_process(
                base, 'app-calc', app_module,
                map_line(LAUNCHER.APPS['calc'], perms='r--p')),
                app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError, 'boosted app module missing: /usr/bin/calc'):
            LAUNCHER.validate_state(mutate_process(
                base, 'app-calc', app_module, map_line('/usr/bin/calc2')),
                app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError, 'M booster module in app missing'):
            LAUNCHER.validate_state(mutate_process(base, 'app-calc', mbooster + '\n', ''),
                                    app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError, 'applauncherd library in app missing'):
            LAUNCHER.validate_state(mutate_process(base, 'app-calc', launcherd + '\n', ''),
                                    app='calc', app_pid=APP_PID)

    def test_compat_events_reject_grants_and_unknown_audit_lines(self):
        with self.assertRaisesRegex(ValueError,
                                    'launcher adapter rejected a credential or confinement request'):
            LAUNCHER.validate_state(calc_state(compat=[
                invoker_event(), app_event(),
                'N00_LAUNCHER_COMPAT event=reject-peer name=credentials value=1']),
                app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError,
                                    'launcher adapter rejected a credential or confinement request'):
            LAUNCHER.validate_state(calc_state(compat=[
                invoker_event(), app_event(),
                'N00_LAUNCHER_COMPAT event=reject-confine name=/usr/bin/calc value=0']),
                app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError, 'no matching adapter app grant'):
            LAUNCHER.validate_state(calc_state(compat=[invoker_event()]),
                                    app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError, 'no matching adapter app grant'):
            LAUNCHER.validate_state(calc_state(compat=[
                invoker_event(), app_event(pid=APP_PID + 1)]),
                app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError,
                                    'unexpected adapter grant for another application'):
            LAUNCHER.validate_state(calc_state(compat=[
                invoker_event(), app_event(),
                app_event('notes', APP_PID)]), app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError, 'no verified invoker credential request'):
            LAUNCHER.validate_state(calc_state(compat=[app_event()]),
                                    app='calc', app_pid=APP_PID)
        for value in (DAEMON_PID, APP_PID, -1):
            with self.subTest(invoker_value=value):
                with self.assertRaisesRegex(ValueError,
                                            'adapter invoker PID is not a live invoker'):
                    LAUNCHER.validate_state(calc_state(compat=[
                        invoker_event(value), app_event()]),
                        app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError, 'unexpected launcher adapter event: other'):
            LAUNCHER.validate_state(calc_state(compat=[
                invoker_event(), app_event(),
                'N00_LAUNCHER_COMPAT event=other value=1']),
                app='calc', app_pid=APP_PID)

    def test_compat_invoker_must_be_the_original_home_child(self):
        base = calc_state()
        self.assertEqual(LAUNCHER.validate_state(
            base, app='calc', app_pid=APP_PID, home_pid=HOME_PID)['invokers'],
            [INVOKER_PID])
        # Home detaches invoker (PPid 1) or is its direct parent.
        detached = mutate_process(base, 'invoker', 'PPid:\t1', f'PPid:\t{HOME_PID}')
        self.assertEqual(LAUNCHER.validate_state(
            detached, app='calc', app_pid=APP_PID, home_pid=HOME_PID)['invokers'],
            [INVOKER_PID])
        for bad_ppid in (2, DAEMON_PID, HOME_PID + 1):
            with self.subTest(ppid=bad_ppid):
                mutated = mutate_process(base, 'invoker', 'PPid:\t1', f'PPid:\t{bad_ppid}')
                with self.assertRaisesRegex(
                        ValueError, 'invoker parent is inconsistent with the original Home process'):
                    LAUNCHER.validate_state(mutated, app='calc', app_pid=APP_PID,
                                            home_pid=HOME_PID)
        with self.assertRaisesRegex(ValueError, 'original invoker executable identity mismatch'):
            LAUNCHER.validate_state(mutate_process(
                base, 'invoker', f'N00_LAUNCHER_EXE {LAUNCHER.INVOKER_EXE}',
                'N00_LAUNCHER_EXE /usr/bin/calc'), app='calc', app_pid=APP_PID)
        with self.assertRaisesRegex(ValueError, 'original invoker executable identity mismatch'):
            LAUNCHER.validate_state(mutate_process(
                base, 'invoker', f'{LAUNCHER.INVOKER_MD5}  /proc/{INVOKER_PID}/exe',
                f'{"0" * 32}  /proc/{INVOKER_PID}/exe'), app='calc', app_pid=APP_PID)

    def test_process_pid_reuse_across_roles_is_rejected(self):
        # A forged second process reusing an existing PID duplicates that
        # PID's /proc/<pid>/exe evidence and cannot masquerade as an invoker
        # or booster.  This covers "invoker pid reuse" at the PID level.
        base = calc_state()
        forged_invoker = process_block(
            'invoker', APP_PID, name='invoker', exe=LAUNCHER.INVOKER_EXE,
            md5=LAUNCHER.INVOKER_MD5, ppid=1, maps=[map_line(LAUNCHER.INVOKER_EXE)])
        with self.assertRaisesRegex(ValueError, 'duplicate launcher component digest'):
            LAUNCHER.validate_state(append_state_lines(base, forged_invoker),
                                    app='calc', app_pid=APP_PID, home_pid=HOME_PID)
        forged_booster = process_block(
            'e', DAEMON_PID, name='booster-e', exe=LAUNCHER.DAEMON_EXE,
            md5=LAUNCHER.APPLAUNCHERD_MD5, ppid=DAEMON_PID, maps=booster_maps('e'))
        with self.assertRaisesRegex(ValueError, 'duplicate launcher component digest'):
            LAUNCHER.validate_state(append_state_lines(initial_state(), forged_booster),
                                    initial=True)


class LauncherStartAndAppBlockTests(unittest.TestCase):
    def test_validate_start_accepts_one_initial_state_block(self):
        data = (b'boot log\nN00_LAUNCHER_START_EXIT_0\n' + initial_state() +
                b'\nN00_LAUNCHER_START_DONE\n')
        result = LAUNCHER.validate_start(data)
        self.assertEqual(result['daemon_pid'], DAEMON_PID)
        self.assertEqual(result['boosters'], BOOSTER_PIDS)
        self.assertEqual(result['applications'], {})
        self.assertEqual(result['compat_events'], 0)
        self.assertEqual(result['components_verified'], len(EXPECTED_COMPONENTS))

    def test_validate_start_rejects_missing_duplicate_or_unbalanced_blocks(self):
        for data in (b'N00_LAUNCHER_START_DONE\n',
                     initial_state() + b'\n' + initial_state()):
            with self.subTest(data=data[:50]):
                with self.assertRaisesRegex(ValueError,
                                            'expected exactly one launcher startup state block'):
                    LAUNCHER.validate_start(data)
        with self.assertRaisesRegex(ValueError, 'unbalanced'):
            LAUNCHER.validate_start(b'N00_LAUNCHER_STATE_BEGIN\npartial\n')

    def test_validate_start_rejects_non_initial_state(self):
        with self.assertRaisesRegex(ValueError, 'application already running before the Home tap'):
            LAUNCHER.validate_start(calc_state())
        compat_only = initial_state(compat=[invoker_event()])
        with self.assertRaisesRegex(ValueError, 'unexpected launcher adapter event before app launch'):
            LAUNCHER.validate_start(compat_only)

    def test_validate_app_block_accepts_one_non_initial_app_state(self):
        for app, state in (('calc', calc_state()), ('notes', notes_state())):
            with self.subTest(app=app):
                data = b'observation\n' + state + b'\nN00_CALC_EXIT_opened_0\n'
                result = LAUNCHER.validate_app_block(
                    data, app, app_pid=APP_PID, home_pid=HOME_PID,
                    daemon_pid=DAEMON_PID)
                self.assertEqual(result['applications'], {app: APP_PID})
                self.assertEqual(result['app']['pid'], APP_PID)
                self.assertEqual(result['app']['ppid'], DAEMON_PID)
                self.assertEqual(result['app']['app_module'], LAUNCHER.APPS[app])

    def test_validate_app_block_requires_one_matching_non_initial_state(self):
        good = b'observation\n' + calc_state() + b'\nN00_CALC_EXIT_opened_0\n'
        for data in (b'observation only\n', calc_state() + b'\n' + calc_state()):
            with self.subTest(data=data[:40]):
                with self.assertRaisesRegex(
                        ValueError,
                        'expected exactly one launcher state block per application observation'):
                    LAUNCHER.validate_app_block(data, 'calc', app_pid=APP_PID,
                                                home_pid=HOME_PID, daemon_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError, 'unexpected boosted application process set'):
            LAUNCHER.validate_app_block(initial_state(), 'calc', app_pid=APP_PID,
                                        home_pid=HOME_PID, daemon_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError, 'unexpected boosted application process set'):
            LAUNCHER.validate_app_block(good, 'notes', app_pid=APP_PID,
                                        home_pid=HOME_PID, daemon_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError, 'boosted application PID differs from the inspector'):
            LAUNCHER.validate_app_block(good, 'calc', app_pid=APP_PID + 1,
                                        home_pid=HOME_PID, daemon_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError, 'applauncherd PID changed during the probe'):
            LAUNCHER.validate_app_block(good, 'calc', app_pid=APP_PID,
                                        home_pid=HOME_PID, daemon_pid=DAEMON_PID + 1)


class CalculatorLauncherSerialTests(unittest.TestCase):
    def test_default_direct_mode_still_validates(self):
        result = CALC.validate_serial(calc_serial(launcher_mode='direct'), CALC_HOME)
        self.assertEqual(result['pid'], APP_PID)
        self.assertEqual(result['window'], '00a00002')
        self.assertEqual(result['runtime_md5'], CALC.CALC_MD5)
        self.assertTrue(result['same_instance_resumed'])
        self.assertEqual(result['launcher_mode'], 'direct')
        self.assertNotIn('launcher_stages', result)

    def test_original_mode_validates_the_complete_calculator_lifecycle(self):
        result = CALC.validate_serial(calc_serial(), CALC_HOME,
                                      launcher_mode='original', launcher_pid=DAEMON_PID)
        self.assertEqual(result['pid'], APP_PID)
        self.assertEqual(result['window'], '00a00002')
        self.assertEqual(result['runtime_md5'], CALC.CALC_MD5)
        self.assertTrue(result['same_instance_resumed'])
        self.assertEqual(result['home_returns'], 2)
        self.assertEqual(result['observations'], list(CALC.STAGES))
        self.assertEqual(result['launcher_mode'], 'original')
        self.assertEqual(set(result['launcher_stages']), set(CALC.STAGES))
        before = result['launcher_stages']['before']
        self.assertEqual(before['daemon_pid'], DAEMON_PID)
        self.assertEqual(before['applications'], {})
        self.assertEqual(before['boosters'], BOOSTER_PIDS)
        self.assertEqual(before['compat_events'], 0)
        for stage in CALC.STAGES[1:]:
            with self.subTest(stage=stage):
                summary = result['launcher_stages'][stage]
                self.assertEqual(summary['daemon_pid'], DAEMON_PID)
                self.assertEqual(summary['applications'], {'calc': APP_PID})
                self.assertEqual(summary['invokers'], [INVOKER_PID])
                if stage in ('reopened', 'final'):
                    self.assertEqual(summary['compat_events'], 3)
                    self.assertEqual([event['pid'] for event in summary['invoker_events']],
                                     [INVOKER_PID, REOPEN_INVOKER_PID])
                    self.assertFalse(summary['invoker_events'][1]['live'])
                else:
                    self.assertEqual(summary['compat_events'], 2)
                    self.assertEqual([event['pid'] for event in summary['invoker_events']],
                                     [INVOKER_PID])
                self.assertEqual(summary['app']['pid'], APP_PID)
                self.assertEqual(summary['app']['ppid'], DAEMON_PID)
        self.assertEqual(result['reactivation']['invoker_pid'], REOPEN_INVOKER_PID)
        self.assertEqual(result['reactivation']['previous_invoker_events'], 1)
        # Original mode requires the start-phase daemon PID to bind observations.
        with self.assertRaisesRegex(ValueError, 'boosted Calculator is not owned by original applauncherd'):
            CALC.validate_serial(calc_serial(), CALC_HOME, launcher_mode='original')
        # Original evidence must not pass the default direct-mode gate silently.
        with self.assertRaises(ValueError):
            CALC.validate_serial(calc_serial(), CALC_HOME)

    def test_original_mode_requires_launcher_identity_inside_every_observation(self):
        for stage in ('before', 'opened'):
            with self.subTest(stage=stage, case='missing'):
                data = remove_launcher_state(calc_serial(), *calc_segment(stage))
                with self.assertRaisesRegex(ValueError,
                                            'missing launcher identity in Calculator observation'):
                    CALC.validate_serial(data, CALC_HOME, launcher_mode='original',
                                         launcher_pid=DAEMON_PID)
        data = remove_launcher_state(calc_serial(), *calc_segment('before'))
        data = plant_state_after(data, b'N00_CALC_DONE_before\n', initial_state())
        with self.assertRaisesRegex(ValueError,
                                    'missing launcher identity in Calculator observation'):
            CALC.validate_serial(data, CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)
        duplicated = mutate_between(
            calc_serial(), *calc_segment('opened'), calc_state(),
            calc_state() + b'\n' + calc_state())
        with self.assertRaisesRegex(ValueError,
                                    'missing launcher identity in Calculator observation'):
            CALC.validate_serial(duplicated, CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)

    def test_original_mode_enforces_initial_state_ordering_and_app_names(self):
        before_with_app = mutate_between(
            calc_serial(), *calc_segment('before'), initial_state(), calc_state())
        with self.assertRaisesRegex(ValueError, 'application already running before the Home tap'):
            CALC.validate_serial(before_with_app, CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)
        opened_with_initial = mutate_between(
            calc_serial(), *calc_segment('opened'), calc_state(), initial_state())
        with self.assertRaisesRegex(ValueError, 'unexpected boosted application process set'):
            CALC.validate_serial(opened_with_initial, CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError, 'unexpected boosted application process set'):
            CALC.validate_serial(calc_serial(states={'opened': {'state': notes_state()}}),
                                 CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)

    def test_original_mode_rejects_invoker_hash_direct_boundary_and_binary_identity(self):
        with self.assertRaisesRegex(ValueError, 'original PR1.3 invoker was not installed'):
            CALC.validate_serial(
                calc_serial(states={'opened': {'invoker_md5': '0' * 32}}),
                CALC_HOME, launcher_mode='original', launcher_pid=DAEMON_PID)
        direct_boundary = mutate_between(
            calc_serial(), *calc_segment('opened'), 'N00_X11_WM',
            '# HARMATTAN_QEMU_DIRECT_INVOKER\nN00_X11_WM')
        with self.assertRaisesRegex(ValueError,
                                    'direct-invoker boundary was unexpectedly present'):
            CALC.validate_serial(direct_boundary, CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError,
                                    'running Calculator executable identity mismatch'):
            CALC.validate_serial(calc_serial(states={'sum': {'exe_md5': CALC.CALC_MD5}}),
                                 CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)
        wrong_binary = mutate_between(
            calc_serial(), *calc_segment('sum'),
            f'{CALC.CALC_MD5}  /usr/bin/calc'.encode(),
            f'{"0" * 32}  /usr/bin/calc'.encode())
        with self.assertRaisesRegex(ValueError,
                                    'not the original PR1.3 Calculator executable'):
            CALC.validate_serial(wrong_binary, CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)

    def test_original_mode_rejects_app_identity_ppid_and_pid_mismatch(self):
        for bad_ppid in (1, HOME_PID, DAEMON_PID + 1):
            with self.subTest(ppid=bad_ppid):
                with self.assertRaisesRegex(
                        ValueError, 'boosted Calculator is not owned by original applauncherd'):
                    CALC.validate_serial(
                        calc_serial(states={'opened': {'ppid': bad_ppid}}), CALC_HOME,
                        launcher_mode='original', launcher_pid=DAEMON_PID)
        bad_state_ppid = mutate_process(
            calc_state(), 'app-calc', f'PPid:\t{DAEMON_PID}', 'PPid:\t1')
        with self.assertRaisesRegex(ValueError,
                                    'boosted application is not owned by applauncherd'):
            CALC.validate_serial(calc_serial(states={'opened': {'state': bad_state_ppid}}),
                                 CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)
        for stage_kwargs, label in (
                ({'app_pid': APP_PID + 1, 'state_app_pid': APP_PID}, 'observation pid ahead'),
                ({'state_app_pid': APP_PID + 1}, 'state pid ahead')):
            with self.subTest(case=label):
                with self.assertRaisesRegex(ValueError,
                                            'boosted application PID differs from the inspector'):
                    CALC.validate_serial(calc_serial(states={'opened': stage_kwargs}),
                                         CALC_HOME, launcher_mode='original',
                                         launcher_pid=DAEMON_PID)
        bad_state_md5 = mutate_process(
            calc_state(), 'app-calc', f'{LAUNCHER.APPLAUNCHERD_MD5}  /proc/{APP_PID}/exe',
            f'{"0" * 32}  /proc/{APP_PID}/exe')
        with self.assertRaisesRegex(ValueError,
                                    'boosted application executable is not applauncherd.bin'):
            CALC.validate_serial(calc_serial(states={'opened': {'state': bad_state_md5}}),
                                 CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)
        restarted = calc_serial(states={'reopened': {'app_pid': APP_PID + 1},
                                        'final': {'app_pid': APP_PID + 1}})
        with self.assertRaisesRegex(ValueError,
                                    'Calculator restarted instead of resuming the same instance'):
            CALC.validate_serial(restarted, CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)

    def test_original_mode_rejects_foreground_and_malformed_state_mapping(self):
        for stage, active in (('opened', CALC_HOME['home_window']),
                              ('returned', '00a00002')):
            with self.subTest(stage=stage, active=active):
                with self.assertRaisesRegex(ValueError,
                                            'wrong foreground window after Calculator input'):
                    CALC.validate_serial(
                        calc_serial(states={stage: {'active': active}}), CALC_HOME,
                        launcher_mode='original', launcher_pid=DAEMON_PID)
        missing_map = mutate_process(
            calc_state(), 'app-calc', map_line(LAUNCHER.APPS['calc']) + '\n', '')
        with self.assertRaisesRegex(ValueError, 'boosted app module missing: /usr/bin/calc'):
            CALC.validate_serial(calc_serial(states={'opened': {'state': missing_map}}),
                                 CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)
        malformed_map = mutate_process(
            calc_state(), 'app-calc', map_line(LAUNCHER.APPS['calc']) + '\n',
            'not a /proc maps line\n')
        with self.assertRaisesRegex(ValueError, 'boosted app module missing: /usr/bin/calc'):
            CALC.validate_serial(calc_serial(states={'sum': {'state': malformed_map}}),
                                 CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)
        no_grant = calc_state(compat=[invoker_event()])
        with self.assertRaisesRegex(ValueError, 'no matching adapter app grant'):
            CALC.validate_serial(calc_serial(states={'returned': {'state': no_grant}}),
                                 CALC_HOME, launcher_mode='original',
                                 launcher_pid=DAEMON_PID)


class KeyboardOriginalNotesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = keyboard_frames()
        cls.layout = {
            stage: hashlib.sha256(
                KEYBOARD.portrait_crop(cls.frames[stage], (0, 550, 480, 864))).hexdigest()
            for stage in KEYBOARD.LAYOUT_RGB}

    def validate(self, data, *, frames=None, **kwargs):
        with mock.patch.object(KEYBOARD, 'LAYOUT_RGB', self.layout):
            return KEYBOARD.validate_notes(
                data, NOTES_HOME, self.frames if frames is None else frames, **kwargs)

    def test_default_direct_and_original_notes_fixtures_validate(self):
        direct = self.validate(keyboard_serial(launcher_mode='direct'))
        self.assertEqual(direct['launcher_mode'], 'direct')
        self.assertNotIn('launcher_stages', direct)
        self.assertEqual(direct['saved_text'], 'Qemu')
        original = self.validate(keyboard_serial(), launcher_mode='original',
                                 launcher_pid=DAEMON_PID)
        self.assertEqual(original['launcher_mode'], 'original')
        self.assertEqual(original['saved_text'], 'Qemu')
        self.assertEqual(set(original['launcher_stages']), set(KEYBOARD.STAGES))
        for stage in KEYBOARD.STAGES:
            with self.subTest(stage=stage):
                summary = original['launcher_stages'][stage]
                self.assertEqual(summary['daemon_pid'], DAEMON_PID)
                self.assertEqual(summary['applications'], {'notes': APP_PID})
                self.assertEqual(summary['invokers'], [INVOKER_PID])
                self.assertEqual(summary['compat_events'], 2)
                self.assertEqual(summary['app']['pid'], APP_PID)
                self.assertEqual(summary['app']['ppid'], DAEMON_PID)
                self.assertEqual(summary['app']['app_module'], '/usr/bin/notes')
        # Original evidence under the default direct gate, or direct evidence
        # under the opt-in original gate, is rejected.
        with self.assertRaises(ValueError):
            self.validate(keyboard_serial())
        with self.assertRaisesRegex(ValueError, 'missing launcher identity in Notes observation'):
            self.validate(keyboard_serial(launcher_mode='direct'), launcher_mode='original',
                          launcher_pid=DAEMON_PID)

    def test_same_instance_retap_raises_the_existing_notes_window(self):
        serial = keyboard_serial()
        result = KEYBOARD.validate_resume(serial + keyboard_resume_stage(), NOTES_HOME,
                                          APP_PID, '00000020',
                                          launcher_mode='original', launcher_pid=DAEMON_PID)
        self.assertEqual(result['notes_pid'], APP_PID)
        self.assertEqual(result['window'], '00000020')
        self.assertTrue(result['same_instance'])
        self.assertEqual(result['duplicate_windows'], 0)
        self.assertEqual(result['saved_text'], 'Qemu')
        self.assertEqual(result['launcher']['applications'], {'notes': APP_PID})
        self.assertEqual(result['launcher']['app']['pid'], APP_PID)
        # A visible second Notes window (duplicate instance) is rejected even
        # when the original window is still the foreground window.
        duplicate = keyboard_resume_stage(mapped=[('00000020', 2), ('00000030', 2)])
        with self.assertRaisesRegex(ValueError, 'duplicate Notes window'):
            KEYBOARD.validate_resume(serial + duplicate, NOTES_HOME, APP_PID, '00000020',
                                     launcher_mode='original', launcher_pid=DAEMON_PID)
        # A different foreground window means the re-tap did not raise Notes.
        with self.assertRaisesRegex(ValueError, 'did not raise the original Notes window'):
            KEYBOARD.validate_resume(serial + keyboard_resume_stage(active='00000010'),
                                     NOTES_HOME, APP_PID, '00000020',
                                     launcher_mode='original', launcher_pid=DAEMON_PID)
        # A restarted application after the re-tap (new boosted PID) is not a resume.
        with self.assertRaisesRegex(ValueError, 'did not retain the same instance'):
            KEYBOARD.validate_resume(serial + keyboard_resume_stage(pid=APP_PID + 1),
                                     NOTES_HOME, APP_PID, '00000020',
                                     launcher_mode='original', launcher_pid=DAEMON_PID)
        # Missing launcher identity and a state whose app PID disagrees are rejected.
        with self.assertRaisesRegex(ValueError, 'missing launcher identity'):
            KEYBOARD.validate_resume(serial + keyboard_resume_stage(include_state=False),
                                     NOTES_HOME, APP_PID, '00000020',
                                     launcher_mode='original', launcher_pid=DAEMON_PID)
        mismatch = notes_state(app_pid=APP_PID + 1)
        with self.assertRaises(ValueError):
            KEYBOARD.validate_resume(serial + keyboard_resume_stage(state=mismatch),
                                     NOTES_HOME, APP_PID, '00000020',
                                     launcher_mode='original', launcher_pid=DAEMON_PID)
        # The original-mode resume observation is required exactly once.
        with self.assertRaisesRegex(ValueError, 'missing or duplicate Notes resume observation'):
            KEYBOARD.validate_resume(serial, NOTES_HOME, APP_PID, '00000020',
                                     launcher_mode='original', launcher_pid=DAEMON_PID)

    def test_original_mode_requires_launcher_identity_in_each_stage(self):
        for stage in ('empty', 'saved', 'returned'):
            with self.subTest(stage=stage, case='missing'):
                with self.assertRaisesRegex(ValueError,
                                            'missing launcher identity in Notes observation'):
                    self.validate(keyboard_serial(states={stage: {'include_state': False}}),
                                  launcher_mode='original', launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError, 'missing launcher identity in Notes observation'):
            self.validate(keyboard_serial(states={
                'typed': {'state': notes_state() + b'\n' + notes_state()}}),
                launcher_mode='original', launcher_pid=DAEMON_PID)
        data = keyboard_serial(states={'editor': {'include_state': False}})
        data = plant_state_after(data, b'N00_KEYBOARD_DONE_editor\n', notes_state())
        with self.assertRaisesRegex(ValueError, 'missing launcher identity in Notes observation'):
            self.validate(data, launcher_mode='original', launcher_pid=DAEMON_PID)

    def test_original_mode_rejects_notes_ppid_and_executable_identity(self):
        for bad_ppid in (1, HOME_PID, DAEMON_PID + 1):
            with self.subTest(ppid=bad_ppid):
                with self.assertRaisesRegex(
                        ValueError, 'boosted Notes is not owned by original applauncherd'):
                    self.validate(
                        keyboard_serial(states={'typed': {'ppid': bad_ppid}}),
                        launcher_mode='original', launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError,
                                    'boosted Notes is not owned by original applauncherd'):
            self.validate(keyboard_serial(), launcher_mode='original',
                          launcher_pid=DAEMON_PID + 1)
        with self.assertRaisesRegex(ValueError, 'Notes executable was replaced'):
            self.validate(
                keyboard_serial(states={'saved': {'exe_md5': KEYBOARD.NOTES_MD5}}),
                launcher_mode='original', launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError, 'original Notes binary was replaced'):
            self.validate(
                keyboard_serial(states={'empty': {'binary_md5': '0' * 32}}),
                launcher_mode='original', launcher_pid=DAEMON_PID)

    def test_original_mode_rejects_mismatched_state_identity_and_mapping(self):
        with self.assertRaisesRegex(ValueError, 'unexpected boosted application process set'):
            self.validate(keyboard_serial(states={'typed': {'state': calc_state()}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError,
                                    'boosted application PID differs from the inspector'):
            self.validate(
                keyboard_serial(states={'deleted': {'state_app_pid': APP_PID + 1}}),
                launcher_mode='original', launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError, 'applauncherd PID changed during the probe'):
            self.validate(
                keyboard_serial(states={
                    'deleted': {'state': notes_state(daemon_pid=DAEMON_PID + 200)}}),
                launcher_mode='original', launcher_pid=DAEMON_PID)
        bad_md5 = mutate_process(
            notes_state(), 'app-notes', f'{LAUNCHER.APPLAUNCHERD_MD5}  /proc/{APP_PID}/exe',
            f'{"0" * 32}  /proc/{APP_PID}/exe')
        with self.assertRaisesRegex(ValueError,
                                    'boosted application executable is not applauncherd.bin'):
            self.validate(keyboard_serial(states={'saved': {'state': bad_md5}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)
        missing_map = mutate_process(
            notes_state(), 'app-notes', map_line(LAUNCHER.APPS['notes']) + '\n', '')
        with self.assertRaisesRegex(ValueError, 'boosted app module missing: /usr/bin/notes'):
            self.validate(keyboard_serial(states={'symbols': {'state': missing_map}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)
        malformed_map = mutate_process(
            notes_state(), 'app-notes', map_line(LAUNCHER.APPS['notes']) + '\n',
            'truncated mapping\n')
        with self.assertRaisesRegex(ValueError, 'boosted app module missing: /usr/bin/notes'):
            self.validate(keyboard_serial(states={'again': {'state': malformed_map}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)

    def test_original_mode_rejects_invoker_parent_and_missing_compat_grant(self):
        bad_invoker = mutate_process(notes_state(), 'invoker', 'PPid:\t1', 'PPid:\t7')
        with self.assertRaisesRegex(
                ValueError, 'invoker parent is inconsistent with the original Home process'):
            self.validate(keyboard_serial(states={'editor': {'state': bad_invoker}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)
        no_app_grant = notes_state(compat=[invoker_event()])
        with self.assertRaisesRegex(ValueError, 'no matching adapter app grant'):
            self.validate(keyboard_serial(states={'saved': {'state': no_app_grant}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)
        no_invoker_event = notes_state(compat=[app_event('notes')])
        with self.assertRaisesRegex(ValueError, 'no verified invoker credential request'):
            self.validate(keyboard_serial(states={'returned': {'state': no_invoker_event}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)


class ChineseOriginalNotesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = chinese_frames()
        cls.pins = {
            ('layout_zh', 'keyboard_zh'):
                CHINESE.region_sha(cls.frames['layout_zh'], 'keyboard_zh'),
            ('candidates', 'typed_text'):
                CHINESE.region_sha(cls.frames['candidates'], 'typed_text')}
        cls.english = CHINESE.region_sha(cls.frames['layout_en'], 'keyboard_en')

    def validate(self, data, *, frames=None, **kwargs):
        with mock.patch.object(CHINESE, 'EXPECTED', self.pins), \
             mock.patch.object(CHINESE, 'ENGLISH_LAYOUT_SHA', self.english):
            return CHINESE.validate_notes(
                data, NOTES_HOME, self.frames if frames is None else frames, **kwargs)

    def test_default_direct_and_original_chinese_fixtures_validate(self):
        direct = self.validate(chinese_serial(launcher_mode='direct'))
        self.assertEqual(direct['launcher_mode'], 'direct')
        self.assertNotIn('launcher_stages', direct)
        self.assertEqual(direct['saved_text'], '你好')
        original = self.validate(chinese_serial(), launcher_mode='original',
                                 launcher_pid=DAEMON_PID)
        self.assertEqual(original['launcher_mode'], 'original')
        self.assertEqual(original['saved_text'], '你好')
        self.assertEqual(set(original['launcher_stages']), set(CHINESE.STAGES))
        for stage in CHINESE.STAGES:
            with self.subTest(stage=stage):
                summary = original['launcher_stages'][stage]
                self.assertEqual(summary['daemon_pid'], DAEMON_PID)
                self.assertEqual(summary['applications'], {'notes': APP_PID})
                self.assertEqual(summary['invokers'], [INVOKER_PID])
                self.assertEqual(summary['compat_events'], 2)
                self.assertEqual(summary['app']['pid'], APP_PID)
                self.assertEqual(summary['app']['ppid'], DAEMON_PID)
                self.assertEqual(summary['app']['app_module'], '/usr/bin/notes')
        with self.assertRaises(ValueError):
            self.validate(chinese_serial())
        with self.assertRaisesRegex(ValueError,
                                    'missing launcher identity in Chinese Notes observation'):
            self.validate(chinese_serial(launcher_mode='direct'), launcher_mode='original',
                          launcher_pid=DAEMON_PID)

    def test_original_audit_history_and_negative_offset_window_duplicates(self):
        serial = chinese_serial()
        app_line = app_event('notes').encode() + b'\n'
        duplicate_grant = serial.replace(app_line, app_line * 2)
        with self.assertRaisesRegex(ValueError, 'exactly one adapter app grant'):
            self.validate(duplicate_grant, launcher_mode='original',
                          launcher_pid=DAEMON_PID)
        early_state = notes_state(
            app_pid=APP_PID,
            compat=[invoker_event(), app_event('notes'),
                    invoker_event(RESUME_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaisesRegex(ValueError, 'unexpected launcher audit event before the re-tap'):
            self.validate(chinese_serial(states={'saved': {'state': early_state}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)
        no_invoker = notes_state(app_pid=APP_PID, compat=[app_event('notes')])
        with self.assertRaisesRegex(ValueError, 'no verified invoker credential request'):
            self.validate(chinese_serial(states={'layout_zh': {'state': no_invoker}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)
        base = (b'N00_X11_CLIENTS 00000010,00000020\n'
                b'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 pid=600 '
                b'class=6e6f746573004e6f74657300\n')
        for geometry in ('864x480+-8+0', '864x480+0+-8'):
            with self.subTest(geometry=geometry):
                duplicate = serial.replace(
                    base,
                    b'N00_X11_CLIENTS 00000010,00000020,00000030\n'
                    b'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 pid=600 '
                    b'class=6e6f746573004e6f74657300\n' +
                    f'N00_X11_WINDOW id=00000030 map=2 geometry={geometry} pid=600 '
                    'class=6e6f746573004e6f74657300\n'.encode(), 1)
                with self.assertRaisesRegex(ValueError, 'duplicate Notes window'):
                    self.validate(duplicate, launcher_mode='original',
                                  launcher_pid=DAEMON_PID)

    def test_original_stacking_order_must_put_notes_above_home(self):
        serial = chinese_serial()
        self.validate(serial, launcher_mode='original', launcher_pid=DAEMON_PID)
        for stage in CHINESE.STAGES:
            old = (b'N00_X11_CLIENTS 00000020,00000010\n' if stage == 'returned'
                   else b'N00_X11_CLIENTS 00000010,00000020\n')
            new = (b'N00_X11_CLIENTS 00000010,00000020\n' if stage == 'returned'
                   else b'N00_X11_CLIENTS 00000020,00000010\n')
            bad = mutate_between(
                serial, f'N00_KEYBOARD_BEGIN_{stage}\n'.encode(),
                f'N00_KEYBOARD_DONE_{stage}\n'.encode(), old, new)
            with self.subTest(stage=stage):
                with self.assertRaisesRegex(ValueError, 'below'):
                    self.validate(bad, launcher_mode='original', launcher_pid=DAEMON_PID)

    def test_original_mode_requires_launcher_identity_in_each_stage(self):
        for stage in ('layout_en', 'saved', 'returned'):
            with self.subTest(stage=stage, case='missing'):
                with self.assertRaisesRegex(
                        ValueError,
                        'missing launcher identity in Chinese Notes observation'):
                    self.validate(chinese_serial(states={stage: {'include_state': False}}),
                                  launcher_mode='original', launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(
                ValueError, 'missing launcher identity in Chinese Notes observation'):
            self.validate(chinese_serial(states={
                'committed': {'state': notes_state() + b'\n' + notes_state()}}),
                launcher_mode='original', launcher_pid=DAEMON_PID)
        data = chinese_serial(states={'layout_zh': {'include_state': False}})
        data = plant_state_after(data, b'N00_KEYBOARD_DONE_layout_zh\n', notes_state())
        with self.assertRaisesRegex(
                ValueError, 'missing launcher identity in Chinese Notes observation'):
            self.validate(data, launcher_mode='original', launcher_pid=DAEMON_PID)

    def test_original_mode_rejects_notes_ppid_and_executable_identity(self):
        for bad_ppid in (1, HOME_PID, DAEMON_PID + 1):
            with self.subTest(ppid=bad_ppid):
                with self.assertRaisesRegex(
                        ValueError, 'boosted Notes is not owned by original applauncherd'):
                    self.validate(chinese_serial(states={'layout_zh': {'ppid': bad_ppid}}),
                                  launcher_mode='original', launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError,
                                    'boosted Notes is not owned by original applauncherd'):
            self.validate(chinese_serial(), launcher_mode='original',
                          launcher_pid=DAEMON_PID + 1)
        with self.assertRaisesRegex(ValueError, 'Notes executable was replaced'):
            self.validate(
                chinese_serial(states={'saved': {'exe_md5': KEYBOARD.NOTES_MD5}}),
                launcher_mode='original', launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError, 'original Notes binary was replaced'):
            self.validate(
                chinese_serial(states={'layout_en': {'binary_md5': '0' * 32}}),
                launcher_mode='original', launcher_pid=DAEMON_PID)

    def test_original_mode_rejects_foreground_state_identity_and_mapping(self):
        with self.assertRaisesRegex(ValueError,
                                    'Chinese Pinyin workflow did not return to Home'):
            self.validate(
                chinese_serial(states={'returned': {'active': '00000020'}}),
                launcher_mode='original', launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError, 'unexpected boosted application process set'):
            self.validate(chinese_serial(states={'candidates': {'state': calc_state()}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)
        with self.assertRaisesRegex(ValueError,
                                    'boosted application PID differs from the inspector'):
            self.validate(
                chinese_serial(states={'committed': {'state_app_pid': APP_PID + 1}}),
                launcher_mode='original', launcher_pid=DAEMON_PID)
        missing_map = mutate_process(
            notes_state(), 'app-notes', map_line(LAUNCHER.APPS['notes']) + '\n', '')
        with self.assertRaisesRegex(ValueError, 'boosted app module missing: /usr/bin/notes'):
            self.validate(chinese_serial(states={'saved': {'state': missing_map}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)
        bad_invoker = mutate_process(notes_state(), 'invoker', 'PPid:\t1', 'PPid:\t7')
        with self.assertRaisesRegex(
                ValueError, 'invoker parent is inconsistent with the original Home process'):
            self.validate(chinese_serial(states={'committed': {'state': bad_invoker}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)

    def test_original_mode_requires_adapter_app_and_invoker_events(self):
        no_app_grant = notes_state(compat=[invoker_event()])
        with self.assertRaisesRegex(ValueError, 'no matching adapter app grant'):
            self.validate(chinese_serial(states={'saved': {'state': no_app_grant}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)
        no_invoker_event = notes_state(compat=[app_event('notes')])
        with self.assertRaisesRegex(ValueError, 'no verified invoker credential request'):
            self.validate(chinese_serial(states={'returned': {'state': no_invoker_event}}),
                          launcher_mode='original', launcher_pid=DAEMON_PID)



class ActivationInvokerDigestTests(unittest.TestCase):
    """A single-instance activation invoker exits after raising the window."""

    digest_event = (f'N00_LAUNCHER_COMPAT event=invoker value={INVOKER_PID} '
                    f'exe_md5={LAUNCHER.INVOKER_MD5}')

    def test_live_invoker_digest_must_match(self):
        result = LAUNCHER.validate_state(
            calc_state(compat=[self.digest_event, app_event()]),
            app='calc', app_pid=APP_PID)
        self.assertEqual(result['invoker_events'], [{
            'pid': INVOKER_PID, 'live': True, 'exe_md5': LAUNCHER.INVOKER_MD5}])
        bad = (f'N00_LAUNCHER_COMPAT event=invoker value={INVOKER_PID} '
               + 'exe_md5=' + '0' * 32)
        with self.assertRaisesRegex(ValueError, 'invoker audit executable digest mismatch'):
            LAUNCHER.validate_state(calc_state(compat=[bad, app_event()]),
                                    app='calc', app_pid=APP_PID)

    def test_dead_activation_invoker_requires_the_pinned_digest(self):
        dead = calc_state(include_invoker=False,
                          compat=[self.digest_event, app_event()])
        result = LAUNCHER.validate_state(dead, app='calc', app_pid=APP_PID)
        self.assertEqual(result['invokers'], [])
        self.assertEqual(result['invoker_events'], [{
            'pid': INVOKER_PID, 'live': False, 'exe_md5': LAUNCHER.INVOKER_MD5}])
        # A dead invoker without an audit digest stays a strict failure.
        with self.assertRaisesRegex(ValueError, 'adapter invoker PID is not a live invoker'):
            LAUNCHER.validate_state(
                calc_state(include_invoker=False,
                           compat=[invoker_event(), app_event()]),
                app='calc', app_pid=APP_PID)
        # A dead invoker with any other digest is rejected too.
        wrong = (f'N00_LAUNCHER_COMPAT event=invoker value={INVOKER_PID} '
                 + 'exe_md5=' + 'f' * 32)
        with self.assertRaisesRegex(ValueError, 'adapter invoker PID is not a live invoker'):
            LAUNCHER.validate_state(
                calc_state(include_invoker=False, compat=[wrong, app_event()]),
                app='calc', app_pid=APP_PID)
        # Malformed digest lengths are not silently treated as absent.
        for bad in ('exe_md5=' + 'a' * 31, 'exe_md5=' + 'a' * 33,
                    'exe_md5=' + 'g' * 32, 'exe_md5='):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError,
                                            'malformed launcher adapter audit line'):
                    LAUNCHER.parse_state(calc_state(
                        include_invoker=False,
                        compat=[f'N00_LAUNCHER_COMPAT event=invoker value={INVOKER_PID} ' + bad,
                                app_event()]))

    def test_calculator_desktop_uses_the_original_single_instance_option(self):
        line = LAUNCHER.DESKTOP_EXEC['/usr/share/applications/calc.desktop']
        self.assertEqual('Exec=/usr/bin/invoker --single-instance --wait-term --type=m '
                         '/usr/bin/calc -local-theme', line)
        # Splash belongs to the later stage: the snapshot Exec lines drop the
        # stock --splash arguments so the unadapted original splash path does
        # not black the screen before the boosted application paints.
        self.assertNotIn('--splash', line)
        for path, line in LAUNCHER.DESKTOP_EXEC.items():
            self.assertNotIn('--splash', line)
        script = (SCRIPTS / 'launcher-guest.sh').read_text()
        # The snapshot removes calc.desktop's X-Maemo-Service so Home executes
        # the invoker entry instead of calling com.nokia.MApplicationIf.launch
        # (which has no reply in the boosted process).
        self.assertIn('/^X-Maemo-Service=/d', script)
        self.assertIn('--single-instance --wait-term', script)
        self.assertIn('s| --splash [^ ]*||', script)
        self.assertIn('s| --splash=[^ ]*||', script)


if __name__ == '__main__':
    unittest.main()
