"""Original PR1.3 invoker/applauncherd/M-booster launch-chain evidence.

The launch adapter is QEMU-only: stock invoker and applauncherd run unchanged,
while a preloaded library binds the launch grant to a verified invoker peer
and allows only the two reviewed applications. This module validates the
pinned component digests, daemon/booster process identities, Qt prewarm,
app module mappings, invoker ownership and the adapter's audit events.
"""
import hashlib
import os
from pathlib import Path
import re
import subprocess

SCRIPTS = Path(__file__).resolve().parent
COMPONENTS = {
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
APPLAUNCHERD_MD5 = COMPONENTS['/usr/bin/applauncherd.bin']
INVOKER_MD5 = COMPONENTS['/usr/bin/invoker']
DAEMON_EXE = '/usr/bin/applauncherd.bin'
INVOKER_EXE = '/usr/bin/invoker'
SOCKETS = ('/tmp/boostm', '/tmp/boostq', '/tmp/booste', '/tmp/boostd')
DESKTOP_EXEC = {
    '/usr/share/applications/calc.desktop':
        'Exec=/usr/bin/invoker --single-instance --wait-term --type=m /usr/bin/calc -local-theme',
    '/usr/share/applications/notes.desktop':
        'Exec=/usr/bin/invoker --single-instance --wait-term --delay=10 --type=m /usr/bin/notes '
        '-local-theme -showWindow %U',
    '/usr/share/dbus-1/services/com.nokia.calc.service':
        'Exec=/usr/bin/invoker --type=m /usr/bin/calc -local-theme',
    '/usr/share/dbus-1/services/com.nokia.notes.service':
        'Exec=/usr/bin/invoker --wait-term --delay=10 --type=m /usr/bin/notes -local-theme -showWindow',
}
BOOSTERS = {'m': 'libmbooster.so', 'e': 'libebooster.so', 'q': 'libqtbooster.so',
            'd': 'libqdeclarativebooster.so'}
APPS = {'calc': '/usr/bin/calc', 'notes': '/usr/bin/notes'}
USER_UID = 29999

_STATE_START = b'N00_LAUNCHER_STATE_BEGIN'
_STATE_END = b'N00_LAUNCHER_STATE_END'


def prepare():
    """Build the launch adapter and return the guest payloads it needs."""
    subprocess.run(['sh', str(SCRIPTS / 'build-launcher-compat.sh')], check=True)
    work = Path(os.environ.get('HARMATTAN_PREBUILT_HELPERS')
                or os.environ.get('HARMATTAN_PORT_WORKSPACE',
                                  SCRIPTS.parents[1] / 'extracted/qemu-arm64-port'))
    adapter = (work / 'launcher-guest/n00-launcher-compat.so').read_bytes()
    script = (SCRIPTS / 'launcher-guest.sh').read_bytes()
    return {
        'launcher-guest.sh': script,
        'n00-launcher-compat.so': adapter,
    }, {
        'mode': 'original',
        'components_md5': dict(COMPONENTS),
        'payload_sha256': {
            'launcher-guest.sh': hashlib.sha256(script).hexdigest(),
            'n00-launcher-compat.so': hashlib.sha256(adapter).hexdigest(),
        },
        'scope': 'PR1.3 original invoker/applauncherd/M booster with QEMU-only '
                 'session credential adapter; Calculator and Notes only',
    }


def _unique(pattern, data, flags=re.M):
    records = re.findall(pattern, data, flags)
    if len(records) != 1:
        raise ValueError('missing or ambiguous launcher evidence')
    return records[0]


def state_blocks(data):
    data = data.replace(b'\r', b'')
    lines = data.splitlines()
    if lines.count(_STATE_START) != lines.count(_STATE_END):
        raise ValueError('unbalanced launcher state evidence')
    blocks = re.findall(rb'(?:^|\n)' + _STATE_START + rb'\n(.*?)\n' + _STATE_END, data, re.S)
    if len(blocks) != lines.count(_STATE_START):
        raise ValueError('malformed launcher state evidence')
    return blocks


def strip_state(data):
    """Remove launcher state blocks before validation of legacy observations."""
    data = data.replace(b'\r', b'')
    starts = data.splitlines().count(_STATE_START)
    if starts != data.splitlines().count(_STATE_END):
        raise ValueError('unbalanced launcher state evidence')
    if not starts:
        return data
    stripped = re.sub(rb'(?:^|\n)' + _STATE_START + rb'\n.*?\n' + _STATE_END + rb'(?:\n|$)', b'\n',
                      data, flags=re.S)
    if len(state_blocks(data)) != starts:
        raise ValueError('malformed launcher state evidence')
    return stripped


def _status(block, pid):
    match = re.search(
        rb'^Name:\s*(\S+)\nState:\s*([RSD])\b[^\n]*\nTgid:\s*(\d+)\nPid:\s*(\d+)\n'
        rb'PPid:\s*(\d+)\nTracerPid:\s*0\nUid:\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\n'
        rb'Gid:\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\n', block, re.M)
    if not match:
        raise ValueError('launcher process status is missing or malformed')
    name = match.group(1)
    state = match.group(2)
    tgid, actual_pid = int(match.group(3)), int(match.group(4))
    if tgid != pid or actual_pid != pid:
        raise ValueError('launcher process PID mismatch')
    if tuple(match.group(6, 7, 8, 9)) != (str(USER_UID).encode(),) * 4:
        raise ValueError('launcher process runs as the wrong UID')
    if tuple(match.group(10, 11, 12, 13)) != (str(USER_UID).encode(),) * 4:
        raise ValueError('launcher process runs with the wrong GID')
    return {'name': name.decode(), 'state': state.decode(), 'pid': pid,
            'ppid': int(match.group(5))}


def _parse_processes(body):
    # The begin line carries a role/PID suffix on the same line.
    begins = sum(1 for line in body.splitlines() if line.startswith(b'N00_LAUNCHER_PROCESS_BEGIN '))
    ends = body.splitlines().count(b'N00_LAUNCHER_PROCESS_END')
    chunks = re.findall(
        rb'^N00_LAUNCHER_PROCESS_BEGIN role=(\S+) pid=(\d+)\n(.*?)\nN00_LAUNCHER_PROCESS_END$',
        body, re.M | re.S)
    if begins != ends or len(chunks) != begins:
        raise ValueError('malformed launcher process evidence')
    processes = []
    for role, pid, block in chunks:
        role = role.decode()
        pid = int(pid)
        status = _status(block, pid)
        exe = _unique(rb'^N00_LAUNCHER_EXE (/\S+)$', block).decode()
        md5 = _unique(rb'^([0-9a-f]{32})  /proc/' + str(pid).encode() + rb'/exe$', block).decode()
        maps = []
        for line in block.splitlines():
            match = re.fullmatch(rb'[0-9a-f]+-[0-9a-f]+ ([rwxp-]{4}) [0-9a-f]+ [0-9a-f]+:\d+ \d+\s+(/\S.*)', line)
            if match:
                maps.append((match.group(1).decode(), match.group(2).decode()))
        processes.append({**status, 'role': role, 'exe': exe, 'md5': md5, 'maps': maps})
    return processes


def _parse_compat(body):
    events = []
    for line in body.splitlines():
        if not line.startswith(b'N00_LAUNCHER_COMPAT '):
            continue
        match = re.fullmatch(rb'N00_LAUNCHER_COMPAT event=([a-z-]+)(?: name=([^\s]+))? value=(-?\d+)(?: exe_md5=([0-9a-f]{32}))?', line)
        if not match:
            raise ValueError('malformed launcher adapter audit line')
        event = {'event': match.group(1).decode(),
                 'name': match.group(2).decode() if match.group(2) else None,
                 'value': int(match.group(3))}
        if match.group(4):
            event['exe_md5'] = match.group(4).decode()
        events.append(event)
    return events


def parse_state(body):
    """Parse one inner N00_LAUNCHER_STATE block."""
    if body.startswith(_STATE_START + b'\n'):
        body = body[len(_STATE_START) + 1:]
    if body.endswith(b'\n' + _STATE_END):
        body = body[:-(len(_STATE_END) + 1)]
    mode = _unique(rb'^N00_LAUNCHER_MODE original$', body)
    del mode
    md5_lines = {}
    duplicate = set()
    for match in re.finditer(rb'^([0-9a-f]{32})  (/\S+)$', body, re.M):
        digest, path = match.group(1).decode(), match.group(2).decode()
        if path in md5_lines:
            duplicate.add(path)
        md5_lines[path] = digest
    if duplicate:
        raise ValueError('duplicate launcher component digest: ' + sorted(duplicate)[0])
    sockets = set()
    desktops = {}
    for line in body.splitlines():
        if line.startswith(b'N00_LAUNCHER_SOCKET '):
            path = line.split(b' ', 1)[1].decode()
            if path in sockets:
                raise ValueError('duplicate launcher socket evidence')
            sockets.add(path)
        elif line.startswith(b'N00_LAUNCHER_DESKTOP '):
            rest = line.split(b' ', 1)[1].decode()
            path, _, exec_line = rest.partition(' ')
            if path in desktops or not path.startswith('/'):
                raise ValueError('duplicate or malformed launcher Exec evidence')
            desktops[path] = exec_line
    return {'md5': md5_lines, 'sockets': sockets,
            'desktops': desktops,
            'processes': _parse_processes(body), 'compat': _parse_compat(body)}


def _maps(proc, path, executable=False):
    result = [perms for perms, mapped in proc['maps'] if mapped == path]
    if executable:
        result = [perms for perms in result if perms == 'r-xp']
    return result


def _require_map(proc, path, *, executable=False, what='launcher mapping'):
    if not _maps(proc, path, executable=executable):
        raise ValueError(f'{what} missing: {path}')


def _require_map_prefix(proc, prefix, *, executable=False, what='launcher mapping'):
    if not any(mapped.startswith(prefix) and (not executable or perms == 'r-xp')
               for perms, mapped in proc['maps']):
        raise ValueError(f'{what} missing: {prefix}')


def validate_state(block, *, initial=False, app=None, app_pid=None, home_pid=None,
                   daemon_pid=None):
    """Validate one parsed launcher state snapshot and return its summary."""
    state = parse_state(block)
    for path, expected in COMPONENTS.items():
        if state['md5'].get(path) != expected:
            raise ValueError('launcher component digest mismatch: ' + path)
    if state['sockets'] != set(SOCKETS):
        raise ValueError('original launcher/booster sockets are incomplete')
    if state['desktops'] != DESKTOP_EXEC:
        raise ValueError('Calculator/Notes desktop entries lack the raster local-theme arguments')
    processes = state['processes']
    daemons = [proc for proc in processes if proc['role'] == 'daemon']
    if len(daemons) != 1:
        raise ValueError('expected exactly one original applauncherd process')
    daemon = daemons[0]
    if daemon['exe'] != DAEMON_EXE or daemon['md5'] != APPLAUNCHERD_MD5:
        raise ValueError('applauncherd executable identity mismatch')
    if daemon['state'] == 'D' or daemon['ppid'] < 0:
        raise ValueError('applauncherd is not running')
    _require_map(daemon, '/usr/lib/applauncherd/libapplauncherd.so', executable=True,
                 what='daemon library')
    _require_map(daemon, '/usr/bin/single-instance', executable=True,
                 what='original single-instance plugin')
    if daemon_pid is not None and daemon['pid'] != daemon_pid:
        raise ValueError('applauncherd PID changed during the probe')

    for role in list(BOOSTERS) + ['app-' + name for name in APPS]:
        if sum(1 for proc in processes if proc['role'] == role) > 1:
            raise ValueError('duplicate launcher process role: ' + role)
    boosters = {proc['role']: proc for proc in processes
                if proc['role'] in BOOSTERS}
    required_boosters = set(BOOSTERS) if initial else set(BOOSTERS) - {'m'}
    missing = required_boosters - set(boosters)
    if missing:
        raise ValueError('missing original booster process: ' + sorted(missing)[0])
    for role, proc in boosters.items():
        if proc['exe'] != DAEMON_EXE or proc['md5'] != APPLAUNCHERD_MD5:
            raise ValueError(f'{role} booster executable identity mismatch')
        if proc['ppid'] != daemon['pid']:
            raise ValueError(f'{role} booster is not owned by applauncherd')
        _require_map(proc, '/usr/lib/applauncherd/' + BOOSTERS[role], executable=True,
                     what=f'{role} booster module')
        if role == 'm':
            _require_map_prefix(proc, '/usr/lib/libQtCore.so.4', what='M booster QtCore prewarm')
            _require_map_prefix(proc, '/usr/lib/libQtGui.so.4', what='M booster QtGui prewarm')

    apps = {proc['role']: proc for proc in processes
            if proc['role'].startswith('app-')}
    if initial:
        if apps:
            raise ValueError('application already running before the Home tap')
        if state['compat']:
            raise ValueError('unexpected launcher adapter event before app launch')
    elif app is not None:
        expected_role = 'app-' + app
        if set(apps) != {expected_role}:
            raise ValueError('unexpected boosted application process set')
        proc = apps[expected_role]
        if app_pid is not None and proc['pid'] != app_pid:
            raise ValueError('boosted application PID differs from the inspector')
        if home_pid is not None and proc['pid'] == home_pid:
            raise ValueError('boosted application PID collides with Home')
        if proc['ppid'] != daemon['pid']:
            raise ValueError('boosted application is not owned by applauncherd')
        if proc['exe'] != DAEMON_EXE or proc['md5'] != APPLAUNCHERD_MD5:
            raise ValueError('boosted application executable is not applauncherd.bin')
        _require_map(proc, APPS[app], executable=True, what='boosted app module')
        _require_map(proc, '/usr/lib/applauncherd/libmbooster.so', executable=True,
                     what='M booster module in app')
        _require_map(proc, '/usr/lib/applauncherd/libapplauncherd.so', executable=True,
                     what='applauncherd library in app')
        events = state['compat']
        if any(event['event'].startswith('reject-') for event in events):
            raise ValueError('launcher adapter rejected a credential or confinement request')
        app_events = [event for event in events
                      if event['event'] == 'app' and event['name'] == app]
        if not app_events or any(event['value'] != proc['pid'] for event in app_events):
            raise ValueError('no matching adapter app grant for the boosted PID')
        other_apps = [event for event in events
                      if event['event'] == 'app' and event['name'] != app]
        if other_apps:
            raise ValueError('unexpected adapter grant for another application')
        invoker_events = [event for event in events if event['event'] == 'invoker']
        if not invoker_events:
            raise ValueError('no verified invoker credential request recorded')
        invokers = {proc['pid']: proc for proc in processes if proc['role'] == 'invoker'}
        seen_invoker_pids = set()
        for event in invoker_events:
            if event['value'] in seen_invoker_pids:
                raise ValueError('duplicate launcher adapter invoker event for PID')
            seen_invoker_pids.add(event['value'])
            proc = invokers.get(event['value'])
            if not proc:
                # A single-instance activation invoker exits after the original
                # single-instance plugin raises the existing window. The
                # adapter records the executable digest at credential-request
                # time; accept a dead invoker only with the pinned digest.
                if event.get('exe_md5') == INVOKER_MD5:
                    if event['value'] <= 0:
                        raise ValueError('launcher adapter invoker PID is not positive')
                    continue
                raise ValueError('adapter invoker PID is not a live invoker process')
            if event['value'] <= 0:
                raise ValueError('launcher adapter invoker PID is not positive')
            if event.get('exe_md5') is not None and event['exe_md5'] != INVOKER_MD5:
                raise ValueError('invoker audit executable digest mismatch')
            if proc['exe'] != INVOKER_EXE or proc['md5'] != INVOKER_MD5:
                raise ValueError('original invoker executable identity mismatch')
            # Home detaches invoker (PPid becomes 1); accept only that or a
            # direct Home parent, never an unrelated launcher owner.
            if home_pid is not None and proc['ppid'] not in (1, home_pid):
                raise ValueError('invoker parent is inconsistent with the original Home process')
        unknown = [event for event in events
                   if event['event'] not in ('invoker', 'app')]
        if unknown:
            raise ValueError('unexpected launcher adapter event: ' + unknown[0]['event'])
    result = {
        'daemon_pid': daemon['pid'],
        'boosters': {role: proc['pid'] for role, proc in boosters.items()},
        'applications': {role[4:]: proc['pid'] for role, proc in apps.items()},
        'invokers': [proc['pid'] for proc in processes if proc['role'] == 'invoker'],
        'invoker_events': [{'pid': event['value'],
                            'live': any(proc['pid'] == event['value'] for proc in processes),
                            'exe_md5': event.get('exe_md5')}
                           for event in state['compat'] if event['event'] == 'invoker'],
        'compat_events': len(state['compat']),
        'components_verified': len(COMPONENTS),
        'sockets': sorted(state['sockets']),
        'desktops': sorted(state['desktops']),
    }
    if app is not None and not initial:
        proc = apps['app-' + app]
        result['app'] = {
            'pid': proc['pid'], 'ppid': proc['ppid'], 'uid': USER_UID,
            'exe': proc['exe'], 'exe_md5': proc['md5'],
            'app_module': APPS[app],
            'app_module_rx': _maps(proc, APPS[app], executable=True),
            'mbooster_rx': _maps(proc, '/usr/lib/applauncherd/libmbooster.so', executable=True),
            'launcherd_library_rx': _maps(proc, '/usr/lib/applauncherd/libapplauncherd.so', executable=True),
        }
    return result


def validate_start(data):
    blocks = state_blocks(data)
    if len(blocks) != 1:
        raise ValueError('expected exactly one launcher startup state block')
    return validate_state(blocks[0], initial=True)


def validate_app_block(stage_block, app, *, app_pid, home_pid, daemon_pid):
    """Validate the launcher state nested inside one application observation."""
    blocks = state_blocks(stage_block)
    if len(blocks) != 1:
        raise ValueError('expected exactly one launcher state block per application observation')
    return validate_state(blocks[0], app=app, app_pid=app_pid, home_pid=home_pid,
                          daemon_pid=daemon_pid)


def validate_reactivation(before, after, app, *, app_pid):
    """Require one fresh invoker activation for a single-instance re-tap.

    ``before`` is the validated summary at the return to Home and ``after``
    the summary after the re-tap.  The adapter audit log is cumulative: every
    earlier event must remain in order and exactly one new invoker activation
    event with a positive PID not seen earlier must be appended.  The boosted
    application keeps its PID and its existing adapter grant, so no new
    application launch is recorded.
    """
    if before.get('applications') != {app: app_pid}:
        raise ValueError('unexpected application set at the return to Home')
    if after.get('applications') != {app: app_pid}:
        raise ValueError('reactivation launched a different application or a second instance')
    if (before.get('app', {}).get('pid') != app_pid or
            after.get('app', {}).get('pid') != app_pid):
        raise ValueError('boosted application PID changed after reactivation')
    if before.get('daemon_pid') != after.get('daemon_pid'):
        raise ValueError('applauncherd PID changed during reactivation')
    old_events = before.get('invoker_events')
    new_events = after.get('invoker_events')
    if (not isinstance(old_events, list) or not old_events or
            not isinstance(new_events, list)):
        raise ValueError('missing invoker activation history for reactivation validation')
    if any(not isinstance(event, dict) or isinstance(event.get('pid'), bool) or
           not isinstance(event.get('pid'), int) or event['pid'] <= 0
           for event in old_events):
        raise ValueError('invoker activation history contains an invalid PID')
    if new_events[:len(old_events)] != old_events:
        raise ValueError('invoker activation history is stale or reordered after re-tap')
    if len(new_events) != len(old_events) + 1:
        raise ValueError('reactivation must add exactly one new invoker activation event')
    fresh = new_events[-1]
    pid = fresh.get('pid') if isinstance(fresh, dict) else None
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        raise ValueError('reactivation invoker PID is not a valid positive PID')
    earlier = [event['pid'] for event in old_events]
    if pid in earlier:
        raise ValueError('reactivation reused an earlier invoker PID instead of a fresh activation')
    reserved = {app_pid, after.get('daemon_pid')}
    reserved.update((after.get('boosters') or {}).values())
    reserved.update((before.get('boosters') or {}).values())
    if pid in reserved:
        raise ValueError('reactivation invoker PID collides with another launcher process')
    if fresh.get('exe_md5') is not None and fresh['exe_md5'] != INVOKER_MD5:
        raise ValueError('reactivation invoker audit executable digest mismatch')
    if before.get('compat_events', 0) + 1 != after.get('compat_events', 0):
        raise ValueError('reactivation added unexpected launcher audit events')
    before_grants = before.get('compat_events', 0) - len(old_events)
    after_grants = after.get('compat_events', 0) - len(new_events)
    if before_grants != after_grants:
        raise ValueError('reactivation recorded a new application grant')
    return {'invoker_pid': pid, 'live': fresh.get('live'),
            'exe_md5': fresh.get('exe_md5'),
            'previous_invoker_events': len(old_events)}
