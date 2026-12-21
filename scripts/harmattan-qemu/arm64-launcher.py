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
        if len(app_events) != 1:
            raise ValueError('expected exactly one adapter app grant for the boosted PID')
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
            if home_pid is not None and event['value'] == home_pid:
                raise ValueError('launcher adapter invoker PID collides with the Home process')
            proc = invokers.get(event['value'])
            if not proc:
                # A single-instance activation invoker exits after the original
                # single-instance plugin raises the existing window. The
                # adapter records the executable digest at credential-request
                # time; accept a dead invoker only with the pinned digest.
                if event.get('exe_md5') == INVOKER_MD5:
                    if event['value'] <= 0:
                        raise ValueError('launcher adapter invoker PID is not positive')
                    collisions = {daemon['pid']} | {item['pid'] for item in boosters.values()}
                    if app is not None and not initial:
                        collisions.add(apps['app-' + app]['pid'])
                    if event['value'] in collisions:
                        raise ValueError('launcher adapter invoker PID collides with another launcher process')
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
        'home_pid': home_pid,
        'boosters': {role: proc['pid'] for role, proc in boosters.items()},
        'applications': {role[4:]: proc['pid'] for role, proc in apps.items()},
        'invokers': [proc['pid'] for proc in processes if proc['role'] == 'invoker'],
        'invoker_events': [{'pid': event['value'],
                            'live': any(proc['pid'] == event['value'] for proc in processes),
                            'exe_md5': event.get('exe_md5')}
                           for event in state['compat'] if event['event'] == 'invoker'],
        'audit_events': [{'event': event['event'], 'name': event.get('name'),
                          'value': event['value'],
                          **({'exe_md5': event['exe_md5']}
                             if event.get('exe_md5') is not None else {})}
                         for event in state['compat']],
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


def audit_history(summary):
    """Return ordered immutable audit fields for cross-observation checks.

    The adapter audit log records events in order.  ``live`` is not recorded
    by the adapter: it is derived from the process table at one observation
    and may legitimately change (a short-lived activation invoker can exit
    between observations).  Cross-observation comparisons therefore use only
    ``(event, name, value, exe_md5)``; :func:`validate_state` still validates
    live-process identity and exited-invoker evidence in every sample.
    """
    if not isinstance(summary, dict):
        raise ValueError('missing launcher summary for audit history')
    raw = summary.get('audit_events')
    if not isinstance(raw, list):
        raise ValueError('missing launcher audit event history')
    events = []
    for event in raw:
        if not isinstance(event, dict):
            raise ValueError('malformed launcher audit event history')
        kind = event.get('event')
        name = event.get('name')
        value = event.get('value')
        digest = event.get('exe_md5')
        if kind not in ('invoker', 'app'):
            raise ValueError('unexpected launcher adapter event in audit history')
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError('launcher audit history contains an invalid PID')
        if digest is not None and digest != INVOKER_MD5:
            raise ValueError('launcher audit history contains an altered executable digest')
        if kind == 'invoker' and name is not None:
            raise ValueError('malformed launcher invoker event in audit history')
        if kind == 'app' and (name is None or digest is not None):
            raise ValueError('malformed launcher app grant in audit history')
        events.append((kind, name, value, digest))
    return events


def _invoker_sample(summary, audit):
    """Cross-check the per-sample invoker list against the audit events."""
    raw = summary.get('invoker_events')
    if not isinstance(raw, list):
        raise ValueError('missing invoker activation history')
    expected = [(event[2], event[3]) for event in audit if event[0] == 'invoker']
    actual = []
    for event in raw:
        if not isinstance(event, dict):
            raise ValueError('malformed invoker activation history')
        actual.append((event.get('pid'), event.get('exe_md5')))
    if actual != expected:
        raise ValueError('invoker activation history disagrees with the audit events')
    return raw


def _reactivation_reserved(summary):
    reserved = {(summary.get('app') or {}).get('pid')}
    reserved.update((summary.get('boosters') or {}).values())
    if summary.get('daemon_pid') is not None:
        reserved.add(summary['daemon_pid'])
    if summary.get('home_pid') is not None:
        reserved.add(summary['home_pid'])
    return reserved


def _live_invoker_pids(summary):
    """Return the invoker-role process PIDs alive in one observation."""
    raw = summary.get('invokers')
    if not isinstance(raw, list):
        raise ValueError('missing live invoker process list')
    pids = set()
    for pid in raw:
        if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
            raise ValueError('invalid live invoker PID in launcher summary')
        pids.add(pid)
    return pids


def validate_reactivation(before, after, app, *, app_pid):
    """Require one fresh invoker activation for a single-instance re-tap.

    The comparison uses the ordered immutable audit events, so an activation
    invoker may be live in one sample and have exited normally in the next.
    Exactly one new invoker event with a positive PID that appeared nowhere in
    the earlier history must be appended; the app grant, app PID and audit
    prefix stay unchanged.  Each sample must already have passed
    :func:`validate_state` for live process identity and exit evidence.
    """
    for name, summary in (('returned', before), ('reopened', after)):
        if not isinstance(summary, dict):
            raise ValueError('missing launcher summary for reactivation validation')
        if summary.get('applications') != {app: app_pid}:
            raise ValueError(f'unexpected application set {name} during reactivation')
        if (summary.get('app') or {}).get('pid') != app_pid:
            raise ValueError('boosted application PID changed after reactivation')
        audit = audit_history(summary)
        grants = [event for event in audit if event[0] == 'app']
        if len(grants) != 1 or grants[0][1] != app or grants[0][2] != app_pid:
            raise ValueError('expected exactly one matching app grant for reactivation')
    if before.get('daemon_pid') != after.get('daemon_pid'):
        raise ValueError('applauncherd PID changed during reactivation')
    old_audit = audit_history(before)
    new_audit = audit_history(after)
    old_events = _invoker_sample(before, old_audit)
    _invoker_sample(after, new_audit)
    if not old_events:
        raise ValueError('missing invoker activation history for reactivation validation')
    if new_audit[:len(old_audit)] != old_audit:
        raise ValueError('invoker activation history is stale or reordered after re-tap')
    tail = new_audit[len(old_audit):]
    if len(tail) != 1 or tail[0][0] != 'invoker':
        raise ValueError('reactivation must add exactly one new invoker activation event')
    fresh = tail[0]
    pid = fresh[2]
    seen = {event['pid'] for event in old_events}
    if pid in seen:
        raise ValueError('reactivation reused an earlier invoker PID instead of a fresh activation')
    if pid in _live_invoker_pids(before):
        raise ValueError('reactivation reused an invoker PID that was already live earlier in the audit period')
    reserved = _reactivation_reserved(before) | _reactivation_reserved(after)
    if pid in reserved:
        raise ValueError('reactivation invoker PID collides with another launcher process')
    if fresh[3] is not None and fresh[3] != INVOKER_MD5:
        raise ValueError('reactivation invoker audit executable digest mismatch')
    before_grants = len([event for event in old_audit if event[0] == 'app'])
    after_grants = len([event for event in new_audit if event[0] == 'app'])
    if before_grants != 1 or after_grants != 1:
        raise ValueError('reactivation recorded a new application grant')
    live = after['invoker_events'][-1].get('live')
    if not isinstance(live, bool):
        raise ValueError('missing invoker liveness sample for reactivation')
    return {'invoker_pid': pid, 'live': live, 'exe_md5': fresh[3],
            'previous_invoker_events': len(old_events)}


def validate_audit_history(observations, app, *, app_pid, reactivation=None,
                           initial_live_invokers=()):
    """Check ordered immutable audit history across one app audit period.

    ``observations`` is the ordered list of ``(label, summary)`` pairs for
    observations where the boosted application is running (the initial empty
    state is validated separately with ``validate_state(initial=True)``).
    Every observation must hold exactly one matching app grant and the same
    application identity.  History may only grow by appending:

    - the first observation is exactly one invoker activation + one app grant;
    - every later observation keeps the earlier audit list as an ordered
      prefix; new invoker events are allowed only at ``reactivation``, where
      exactly one previously unseen positive invoker PID may be appended;
    - any other added, removed, reordered or altered event fails.

    ``initial_live_invokers`` are the invoker-role process PIDs that were
    already alive in the initial snapshot of this audit period (the pre-tap
    state validated with ``validate_state(initial=True)``).  They carry no
    audit event yet, but a re-tap must not present one of them as a fresh
    activation: the PID is already in the earlier live set.

    ``live`` changes are ignored here; each summary was validated separately.
    Returns the activation record for the ``reactivation`` label, else None.
    """
    observations = list(observations)
    if not observations:
        raise ValueError('missing launcher observations for audit history')
    labels = [label for label, _ in observations]
    if len(set(labels)) != len(labels):
        raise ValueError('duplicate launcher observation label for audit history')
    if reactivation is not None and labels.count(reactivation) != 1:
        raise ValueError('missing re-tap observation for audit history')
    reserved = {app_pid}
    for _, summary in observations:
        if not isinstance(summary, dict):
            raise ValueError('missing launcher summary for audit history')
        reserved.update(_reactivation_reserved(summary))
    previous = None
    seen_invokers = set()
    seen_live_invokers = set()
    for pid in initial_live_invokers:
        if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
            raise ValueError('invalid initial live invoker PID for launcher audit history')
        seen_live_invokers.add(pid)
    activation = None
    for label, summary in observations:
        if summary.get('applications') != {app: app_pid}:
            raise ValueError('application set changed during the launcher audit period')
        if (summary.get('app') or {}).get('pid') != app_pid:
            raise ValueError('boosted application PID changed during the launcher audit period')
        events = audit_history(summary)
        raw_invokers = _invoker_sample(summary, events)
        live_invokers = _live_invoker_pids(summary)
        grants = [event for event in events if event[0] == 'app']
        if len(grants) != 1 or grants[0][1] != app or grants[0][2] != app_pid:
            raise ValueError('expected exactly one matching app grant in the launcher audit period')
        invokers = [event for event in events if event[0] == 'invoker']
        if not invokers:
            raise ValueError('no verified invoker credential request recorded')
        if previous is None:
            if (len(events) != 2 or len(invokers) != 1 or
                    events[0][0] != 'invoker' or events[1][0] != 'app'):
                raise ValueError('initial application observation must hold one invoker activation and one app grant')
            seen_invokers.add(invokers[0][2])
            seen_live_invokers.update(live_invokers)
            previous = events
            continue
        if len(events) < len(previous) or events[:len(previous)] != previous:
            raise ValueError('ordered launcher audit history was lost or reordered between observations')
        tail = events[len(previous):]
        if label == reactivation:
            if len(tail) != 1 or tail[0][0] != 'invoker':
                raise ValueError('re-tap must add exactly one new invoker activation event')
            fresh = tail[0]
            if fresh[2] in seen_invokers:
                raise ValueError('re-tap reused an invoker PID that appeared earlier in the audit period')
            if fresh[2] in seen_live_invokers:
                raise ValueError('re-tap reused an invoker PID that was live earlier in the audit period')
            if fresh[2] in reserved:
                raise ValueError('reactivation invoker PID collides with another launcher process')
            seen_invokers.add(fresh[2])
            live = raw_invokers[-1].get('live')
            if not isinstance(live, bool):
                raise ValueError('missing invoker liveness sample for reactivation')
            activation = {'invoker_pid': fresh[2], 'live': live,
                          'exe_md5': fresh[3],
                          'previous_invoker_events': len(invokers) - 1}
        elif tail:
            raise ValueError('unexpected launcher audit event before the re-tap')
        seen_live_invokers.update(live_invokers)
        previous = events
    if reactivation is not None and activation is None:
        raise ValueError('missing invoker activation record for re-tap')
    return activation
