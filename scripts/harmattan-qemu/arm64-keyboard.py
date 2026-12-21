"""Original Maliit/Notes input and raster repaint checks in disposable guests."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import time

SCRIPTS = Path(__file__).resolve().parent
LAUNCHER_SPEC = importlib.util.spec_from_file_location('launcher', SCRIPTS/'arm64-launcher.py')
launcher = importlib.util.module_from_spec(LAUNCHER_SPEC)
LAUNCHER_SPEC.loader.exec_module(launcher)
MOTION_SPEC = importlib.util.spec_from_file_location('keyboard_motion', SCRIPTS/'probe-arm64-keyboard-transitions.py')
motion = importlib.util.module_from_spec(MOTION_SPEC)
MOTION_SPEC.loader.exec_module(motion)
LIBRARIES = {
    '/usr/bin/meego-im-uiserver': 'bf6a04592241f1764a669324a330b0f1',
    '/usr/lib/meego-im-plugins/libmeego-keyboard.so': '3436d74757597eb83207ab86158788c4',
    '/usr/lib/qt4/plugins/inputmethods/libminputcontext.so': '6877d40e5cdba786a62acaaa4ceb20c3',
}
NOTES_MD5 = '59a2e909cacfdcedf2423a85913724bd'
STAGES = ('empty', 'editor', 'typed', 'deleted', 'symbols', 'saved', 'again', 'returned')
# Original, visually reviewed PR1.3 keyboard pixels in the upright 480x314
# keyboard region. Date, caret and live word predictions lie outside it.
LAYOUT_RGB = {
    'editor':'9fd47e91c96fec2a4a71705e48ac220c22f97d77395163d31b808125bad2ee5c',
    'deleted':'cfa16d0fc81345fbaeedff039a85c11fa744cf5f33a497fa624c484cf1576b63',
    'symbols':'a76fd6f031e6b606f91a987439de7bd61ee27b48f4730549892177adb0248a87',
    'again':'9fd47e91c96fec2a4a71705e48ac220c22f97d77395163d31b808125bad2ee5c',
}


def prepare(exercise=False):
    payloads = {'input-method-guest.sh': (SCRIPTS / 'input-method-guest.sh').read_bytes()}
    if exercise:
        subprocess.run(['sh', str(SCRIPTS / 'build-keyboard-probe.sh')], check=True)
        work = Path(os.environ.get('HARMATTAN_PREBUILT_HELPERS') or os.environ.get('HARMATTAN_PORT_WORKSPACE', SCRIPTS.parents[1] / 'extracted/qemu-arm64-port'))
        payloads['keyboard-notes-read'] = (work / 'keyboard-probe/keyboard-notes-read').read_bytes()
    return payloads, {'libraries_md5': LIBRARIES,
                      'payload_sha256': {name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()}}


def unique(pattern, data, flags=re.M):
    matches = re.findall(pattern, data, flags)
    if len(matches) != 1:
        raise ValueError('missing or ambiguous keyboard evidence')
    return matches[0]


def validate_serial(data, minimum_reports=4):
    data = data.replace(b'\r', b'')
    blocks = re.findall(rb'^N00_IME_BEGIN\n(.*?)\nN00_IME_END$', data, re.M | re.S)
    if len(blocks) < minimum_reports or data.splitlines().count(b'N00_IME_BEGIN') != len(blocks) or data.splitlines().count(b'N00_IME_END') != len(blocks):
        raise ValueError('incomplete keyboard service reports')
    previous = None
    for block in blocks:
        pid = unique(rb'^N00_IME_PID ([1-9]\d*)$', block)
        process = unique(rb'^Name:\s*meego-im-uiserv\w*\nState:\s*([RS])[^\n]*\nTgid:\s*(\d+)\nPid:\s*(\d+)\nPPid:[^\n]*\nTracerPid:\s*0\nUid:\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\n', block)
        if process[1:3] != (pid, pid) or process[3:] != (b'29999',) * 4:
            raise ValueError('input method identity or UID changed')
        for path, digest in {**LIBRARIES, '/proc/' + pid.decode() + '/exe': LIBRARIES['/usr/bin/meego-im-uiserver']}.items():
            if unique(rb'^([a-f0-9]{32})  ' + re.escape(path.encode()) + rb'$', block).decode() != digest:
                raise ValueError('input method binary was replaced')
        args = unique(rb'^N00_IME_ARGUMENTS (.+)$', block).split()
        if args != [b'meego-im-uiserver', b'-use-self-composition', b'-software', b'-local-theme', b'-graphicssystem', b'raster']:
            raise ValueError('wrong input method composition path')
        if block.splitlines().count(b'N00_IME_KEYBOARD_MAPPED') != 1:
            raise ValueError('original keyboard plugin was not loaded')
        owner = unique(rb'N00_IME_OWNER_BEGIN\n(.*?)\nN00_IME_OWNER_END', block, re.M | re.S)
        if unique(rb'^\s*uint32 (\d+)$', owner) != pid:
            raise ValueError('Maliit address service has another owner')
        address = unique(rb'N00_IME_ADDRESS_BEGIN\n(.*?)\nN00_IME_ADDRESS_END', block, re.M | re.S)
        value = unique(rb'^\s*variant\s+string "(unix:abstract=/tmp/maliit-server/dbus-[a-zA-Z0-9]+,guid=[a-f0-9]{32})"$', address)
        identity = (pid, value)
        if previous is not None and previous != identity:
            raise ValueError('input method restarted during the test')
        previous = identity
    return {'pid': int(previous[0]), 'uid': 29999, 'same_instance': True, 'reports': len(blocks),
            'address': previous[1].decode(), 'composition': 'original self-composition, raster, no manual redirection'}


def portrait_crop(ppm, box):
    header = b'P6\n864 480\n255\n'
    if not ppm.startswith(header) or len(ppm) != len(header) + 864 * 480 * 3:
        raise ValueError('keyboard crop requires complete native RGB frame')
    pixels = ppm[len(header):]
    left, top, right, bottom = box
    if not (0 <= left < right <= 480 and 0 <= top < bottom <= 864):
        raise ValueError('invalid portrait region')
    return b''.join(pixels[((479-x)*864+y)*3:((479-x)*864+y)*3+3]
                    for y in range(top, bottom) for x in range(left, right))


NOTES_CLASS_HEX = b'6e6f746573004e6f74657300'


def managed_clients(block):
    """Return the managed X11 client list in bottom-to-top stacking order."""
    clients_rows = re.findall(rb'^N00_X11_CLIENTS ([0-9a-f,]+)$', block, re.M)
    if len(clients_rows) != 1:
        raise ValueError('missing or ambiguous managed X11 client list')
    clients = clients_rows[0].split(b',')
    if len(set(clients)) != len(clients):
        raise ValueError('duplicate managed X11 client entries')
    return clients


def mapped_application_window(block, pid, class_hex, *, label='application'):
    """Return the single mapped, managed window ID for a PID and WM_CLASS.

    Every mapped window owned by that PID and class is counted regardless of
    geometry, including signed/negative X11 offsets such as ``864x480+-8+0``.
    A duplicate at another size or position therefore cannot hide behind the
    expected-window pattern.  Unmapped helper windows are not counted.
    """
    clients = managed_clients(block)
    mapped = re.findall(
        rb'^N00_X11_WINDOW id=([a-f0-9]{8}) map=2 geometry=[0-9]+x[0-9]+\+-?[0-9]+\+-?[0-9]+ pid='
        + pid + rb' class=' + class_hex + rb'$', block, re.M)
    if len(mapped) != 1:
        raise ValueError(f'duplicate {label} window or missing mapped {label} window')
    if mapped[0] not in clients:
        raise ValueError(f'{label} is not managed')
    return mapped[0]


def mapped_notes_window(block, pid):
    """Return the single mapped, managed Notes application window ID."""
    return mapped_application_window(block, pid, NOTES_CLASS_HEX, label='Notes')


def validate_notes_stacking(block, home_window, notes_window, active):
    """Verify Notes is above Home while active, and Home above Notes at return.

    ``N00_X11_CLIENTS`` records the inspector's _NET_CLIENT_LIST_STACKING order
    (bottom to top).  The active XID and managed membership alone do not prove
    that Notes is visible: Home could still be stacked above it.  While Notes
    is active it must be above Home; the input method window may remain above
    Notes while typing.  After the workflow returns to Home the order must be
    Home above Notes.
    """
    clients = managed_clients(block)

    def ident(value):
        return value.encode() if isinstance(value, str) else value

    home, notes, active = ident(home_window), ident(notes_window), ident(active)
    if home not in clients:
        raise ValueError('Home window is not managed during Notes observation')
    if notes not in clients:
        raise ValueError('Notes window is not managed')
    home_index, notes_index = clients.index(home), clients.index(notes)
    if active == notes:
        if notes_index < home_index:
            raise ValueError('Notes window is below Home while Notes is active')
    elif active == home:
        if home_index < notes_index:
            raise ValueError('Home window is below Notes after returning to Home')
    else:
        raise ValueError('unexpected active window during Notes observation')


def validate_notes(data, home, frames, *, launcher_mode='direct', launcher_pid=None):
    data = data.replace(b'\r', b'')
    blocks = re.findall(rb'^N00_KEYBOARD_BEGIN_(\w+)\n(.*?)\nN00_KEYBOARD_DONE_\1$', data, re.M | re.S)
    if tuple(stage.decode() for stage, _ in blocks) != STAGES:
        raise ValueError('missing or reordered Notes observations')
    notes_pid = None
    notes_window = None
    launcher_stages = {}
    for stage, block in blocks:
        raw_block = block
        if launcher_mode == 'original':
            launcher_blocks = launcher.state_blocks(raw_block)
            if len(launcher_blocks) != 1:
                raise ValueError('missing launcher identity in Notes observation')
            block = launcher.strip_state(raw_block)
        if block.split(b'\n').count(b'N00_X11_INSPECT_OK') != 1:
            raise ValueError('X11 inspection incomplete in Notes observation')
        if unique(rb'^N00_KEYBOARD_EXIT_' + stage + rb'_(\d+)$', block) != b'0':
            raise ValueError('Notes inspector failed')
        pid = unique(rb'^N00_NOTES_PID ([1-9]\d*)$', block)
        # A disk-wait sample is legitimate while Notes loads its real calendar
        # store. Progress is proved by the later text/save/foreground checks;
        # stopped, traced, zombie or replaced processes are still rejected.
        process = unique(rb'^Name:\s*notes\nState:\s*([RSD])[^\n]*\nTgid:\s*(\d+)\nPid:\s*(\d+)\nPPid:\s*(\d+)\nTracerPid:\s*0\nUid:\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\n', block)
        if process[1:3] != (pid,pid) or process[4:] != (b'29999',)*4:
            raise ValueError('Notes process identity mismatch')
        if unique(rb'^([a-f0-9]{32})  /usr/bin/notes$', block).decode() != NOTES_MD5:
            raise ValueError('original Notes binary was replaced')
        expected_exe_md5 = launcher.APPLAUNCHERD_MD5 if launcher_mode == 'original' else NOTES_MD5
        if unique(rb'^([a-f0-9]{32})  /proc/'+pid+b'/exe$', block).decode() != expected_exe_md5:
            raise ValueError('Notes executable was replaced')
        if launcher_mode == 'original':
            ppid = int(process[3])
            if ppid != launcher_pid:
                raise ValueError('boosted Notes is not owned by original applauncherd')
            launcher_stages[stage.decode()] = launcher.validate_app_block(
                raw_block, 'notes', app_pid=int(pid), home_pid=home['pids']['meegotouchhome'],
                daemon_pid=launcher_pid)
        if notes_pid is not None and pid != notes_pid:
            raise ValueError('Notes did not retain the same instance')
        notes_pid = pid
        if b'QT_IM_MODULE=MInputContext\n' not in block or b'N00_NOTES_INPUT_CONTEXT_MAPPED\n' not in block:
            raise ValueError('Notes input context missing')
        expected = [b'51656D75'] if stage in (b'saved', b'again', b'returned') else []
        rows = re.findall(rb'^N00_NOTES_TEXT_HEX ([A-F0-9]*)$', block, re.M)
        if rows != expected or int(unique(rb'^N00_NOTES_COUNT (\d+)$', block)) != len(expected):
            raise ValueError('real Notes database does not contain the expected keyboard text')
        active = unique(rb'^N00_X11_ACTIVE id=([a-f0-9]{8})$', block)
        window = mapped_notes_window(block, pid)
        if stage == b'returned':
            if active.decode() != home['home_window']:
                raise ValueError('keyboard workflow did not return to Home')
        elif window != active:
            raise ValueError('original Notes window is not focused')
        if not re.search(rb'^N00_X11_WINDOW id=' + window + rb' map=2 geometry=864x480\+0\+0 pid=' + pid + rb' class=' + NOTES_CLASS_HEX + rb'$', block, re.M):
            raise ValueError('original Notes window geometry changed')
        validate_notes_stacking(block, home['home_window'], window, active)
        if notes_window is not None and window.decode() != notes_window:
            raise ValueError('Notes window changed during keyboard workflow')
        notes_window = window.decode()
    if set(frames) != set(STAGES):
        raise ValueError('incomplete keyboard frames')
    # Magnifier residue in the transparent band must clear to the actual blank
    # Notes background. The live prediction candidate near the text is retained.
    band = (0, 440, 480, 530)
    empty_band = portrait_crop(frames['editor'], band)
    if empty_band != b'\xff' * len(empty_band):
        raise ValueError('unexpected empty Notes background in popup band')
    for stage in ('typed','deleted','symbols','again'):
        if portrait_crop(frames[stage], band) != empty_band:
            raise ValueError('keyboard key magnifier left stale pixels: '+stage)
    keyboard_box = (0, 550, 480, 864)
    crops = {stage: portrait_crop(frame, keyboard_box) for stage,frame in frames.items()}
    different = lambda a,b: sum(a[i:i+3] != b[i:i+3] for i in range(0,len(a),3))
    layout_hashes = {stage:hashlib.sha256(crops[stage]).hexdigest() for stage in LAYOUT_RGB}
    if layout_hashes != LAYOUT_RGB:
        raise ValueError('original uppercase, lowercase, symbol or reopened keyboard pixels changed')
    if different(crops['editor'], crops['empty']) < 50000 or different(crops['symbols'], crops['saved']) < 50000:
        raise ValueError('keyboard show, symbol switch or hide had no material effect')
    result = {'notes_pid':int(notes_pid), 'window':notes_window, 'saved_text':'Qemu', 'database_read_only':True,
            'same_instance':True, 'key_magnifier_residue_pixels':0, 'layout_rgb_sha256':layout_hashes,
            'stages':list(STAGES), 'launcher_mode': launcher_mode}
    if launcher_mode == 'original':
        launcher.validate_audit_history(
            [(stage.decode(), launcher_stages[stage.decode()]) for stage, _ in blocks],
            'notes', app_pid=int(notes_pid))
        result['launcher_stages'] = launcher_stages
    return result


def resume_block(data):
    data = data.replace(b'\r', b'')
    if data.count(b'N00_RESUME_BEGIN') != 1 or data.count(b'N00_RESUME_DONE') != 1:
        raise ValueError('missing or duplicate Notes resume observation')
    blocks = re.findall(rb'^N00_RESUME_BEGIN\n(.*?)\nN00_RESUME_DONE$', data, re.M | re.S)
    if len(blocks) != 1:
        raise ValueError('invalid Notes resume observation boundaries')
    return blocks[0]


def keyboard_launcher_states(data, home, notes_pid, launcher_pid):
    """Validated launcher summaries for all eight English keyboard stages."""
    data = data.replace(b'\r', b'')
    states = []
    for stage in STAGES:
        marker = stage.encode()
        blocks = re.findall(rb'^N00_KEYBOARD_BEGIN_' + marker + rb'\n(.*?)\nN00_KEYBOARD_DONE_' + marker + rb'$',
                            data, re.M | re.S)
        if len(blocks) != 1:
            raise ValueError('missing keyboard observation for Notes audit history: ' + stage)
        states.append((stage, launcher.validate_app_block(
            blocks[0], 'notes', app_pid=notes_pid,
            home_pid=home['pids']['meegotouchhome'], daemon_pid=launcher_pid)))
    return states


def startup_launcher_live_invokers(data, launcher_pid):
    """Return the live invoker PIDs from the optional startup snapshot.

    In the joint serial the launcher startup state block precedes the first
    keyboard observation.  It has no application or audit event yet, so its
    live invoker processes are not in any audit event history; seeding them
    into the audit-period check prevents a re-tap from presenting one of
    those already-running PIDs as a fresh activation.  Fixtures and direct
    resume calls may omit the startup block, in which case there is nothing
    to seed.
    """
    data = data.replace(b'\r', b'')
    boundaries = [position for position in (
        data.find(b'N00_KEYBOARD_BEGIN_'), data.find(b'N00_RESUME_BEGIN'),
        data.find(b'N00_CALC_BEGIN_')) if position != -1]
    prefix = data[:min(boundaries)] if boundaries else data
    blocks = launcher.state_blocks(prefix)
    if len(blocks) > 1:
        raise ValueError('ambiguous launcher startup state before application observations')
    if not blocks:
        return []
    startup = launcher.validate_state(blocks[0], initial=True, daemon_pid=launcher_pid)
    return list(startup['invokers'])


def validate_resume(data, home, notes_pid, notes_window, *, launcher_mode='direct', launcher_pid=None):
    """Re-tapping the Notes icon at Home must raise the same original instance."""
    block = resume_block(data)
    raw_block = block
    if launcher_mode == 'original':
        launcher_blocks = launcher.state_blocks(raw_block)
        if len(launcher_blocks) != 1:
            raise ValueError('missing launcher identity in Notes resume observation')
        block = launcher.strip_state(raw_block)
    if block.split(b'\n').count(b'N00_X11_INSPECT_OK') != 1:
        raise ValueError('X11 inspection incomplete in Notes resume observation')
    if unique(rb'^N00_RESUME_EXIT_(\d+)$', block) != b'0':
        raise ValueError('Notes resume inspector failed')
    pid = unique(rb'^N00_NOTES_PID ([1-9]\d*)$', block)
    if int(pid) != notes_pid:
        raise ValueError('Notes did not retain the same instance after re-tap')
    process = unique(rb'^Name:\s*notes\nState:\s*[RSD][^\n]*\nTgid:\s*(\d+)\nPid:\s*(\d+)\nPPid:\s*(\d+)\nTracerPid:\s*0\nUid:\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\n', block)
    if process[0:2] != (pid, pid) or process[3:] != (b'29999',) * 4:
        raise ValueError('Notes process identity mismatch after re-tap')
    expected_exe_md5 = launcher.APPLAUNCHERD_MD5 if launcher_mode == 'original' else NOTES_MD5
    if unique(rb'^([a-f0-9]{32})  /proc/' + pid + rb'/exe$', block).decode() != expected_exe_md5:
        raise ValueError('Notes executable was replaced after re-tap')
    resumed_state = None
    activation = None
    if launcher_mode == 'original':
        ppid = int(process[2])
        if ppid != launcher_pid:
            raise ValueError('boosted Notes is not owned by original applauncherd after re-tap')
        resumed_state = launcher.validate_app_block(
            raw_block, 'notes', app_pid=int(pid), home_pid=home['pids']['meegotouchhome'],
            daemon_pid=launcher_pid)
        # The adapter audit log is cumulative: check the ordered immutable
        # history across every keyboard observation in this audit period and
        # require the re-tap to add exactly one previously unseen invoker
        # activation with no new application grant or application launch.
        history = keyboard_launcher_states(data, home, int(pid), launcher_pid)
        initial_live = startup_launcher_live_invokers(data, launcher_pid)
        activation = launcher.validate_audit_history(
            history + [('resume', resumed_state)], 'notes',
            app_pid=int(pid), reactivation='resume',
            initial_live_invokers=initial_live)
    if b'QT_IM_MODULE=MInputContext\n' not in block or b'N00_NOTES_INPUT_CONTEXT_MAPPED\n' not in block:
        raise ValueError('Notes input context missing after re-tap')
    rows = re.findall(rb'^N00_NOTES_TEXT_HEX ([A-F0-9]*)$', block, re.M)
    if rows != [b'51656D75'] or int(unique(rb'^N00_NOTES_COUNT (\d+)$', block)) != 1:
        raise ValueError('real Notes database text changed after re-tap')
    active = unique(rb'^N00_X11_ACTIVE id=([a-f0-9]{8})$', block)
    if active.decode() != notes_window:
        raise ValueError('re-tap did not raise the original Notes window')
    window = mapped_notes_window(block, pid)
    if window.decode() != notes_window:
        raise ValueError('re-tap did not retain the original Notes window ID')
    if not re.search(rb'^N00_X11_WINDOW id=' + window + rb' map=2 geometry=864x480\+0\+0 pid=' + pid + rb' class=' + NOTES_CLASS_HEX + rb'$', block, re.M):
        raise ValueError('re-tap changed the original Notes window geometry')
    home_window = home.get('home_window') if isinstance(home, dict) else None
    if not home_window:
        raise ValueError('missing Home window for Notes stacking validation')
    validate_notes_stacking(block, home_window, window, active)
    result = {'notes_pid': int(pid), 'window': active.decode(), 'same_instance': True,
              'duplicate_windows': 0, 'saved_text': 'Qemu'}
    if launcher_mode == 'original':
        result['launcher'] = resumed_state
        result['activation'] = activation
    return result


def run_probe(qmp, serial, wait_line, capture, display, rotation, out, drain, framebuffer):
    recorder = motion.Recorder(qmp,out,drain,framebuffer)
    try:
        return _run_probe(qmp,serial,wait_line,capture,display,rotation,out,drain,framebuffer,recorder)
    finally:
        recorder.save()


def _run_probe(qmp, serial, wait_line, capture, display, rotation, out, drain, framebuffer, recorder):
    if rotation != 270:
        raise ValueError('keyboard probe requires upright portrait')
    measurements = []
    idle_cpu = {}
    def command(text, marker):
        serial.sendall((text + f"; printf '\\n{marker}\\n'\n").encode())
        wait_line(marker.encode())
    def wait(seconds):
        recorder.wait(seconds)
    def pointer(x,y,down):
        qmp.call('input-send-event', {'events':[
            {'type':'abs','data':{'axis':'x','value':round(x*32767/479)}},
            {'type':'abs','data':{'axis':'y','value':round(y*32767/863)}},
            {'type':'btn','data':{'button':'left','down':down}}]})
    def tap(x,y):
        pointer(x,y,True); wait(.12); pointer(x,y,False); wait(.28)
    def idle(stage, delay):
        wait(delay)
        command(f"printf '\\nN00_GUEST_CPU_{stage}_before\\n'; sh /tmp/n00-shell-guest.sh keyboard-cpu", f'N00_GUEST_CPU_DONE_{stage}_before')
        first = framebuffer.sample_process(qmp.process.pid)
        wait(2)
        idle_cpu[stage] = framebuffer.summarize_cpu([first,framebuffer.sample_process(qmp.process.pid)])
        command(f"printf '\\nN00_GUEST_CPU_{stage}_after\\n'; sh /tmp/n00-shell-guest.sh keyboard-cpu", f'N00_GUEST_CPU_DONE_{stage}_after')
    def observe(stage, delay=1):
        wait(delay)
        recorder.finish()
        command(f"printf '\\nN00_KEYBOARD_BEGIN_{stage}\\n'; sh /tmp/n00-shell-guest.sh keyboard-inspect; "
                f"printf '\\nN00_KEYBOARD_EXIT_{stage}_%s\\n' $?", f'N00_KEYBOARD_DONE_{stage}')
        capture('keyboard-'+stage)
        print('KEYBOARD: '+stage, flush=True)
        if stage in ('empty','editor','saved','returned'):
            idle(stage, 10 if stage == 'returned' else .5)
    idle('home',10)
    probe = framebuffer.FrameProbe(qmp, out/'keyboard-timing', drain)
    command('sh /tmp/n00-shell-guest.sh keyboard-prepare', 'N00_KEYBOARD_PREPARED')
    launched = time.monotonic()
    # The actual, partially visible Notes icon in Home's sixth row. This also
    # exercises inherited MInputContext and the existing direct-invoker path.
    tap(70,827)
    while True:
        sample = probe.read()
        rgb = framebuffer.framebuffer_rgb(probe.dump.read_bytes())
        body = portrait_crop(b'P6\n864 480\n255\n'+rgb,(0,36,480,864))
        if hashlib.sha256(body).hexdigest() == 'e179504c7797c854beae23c7c4f23906be6ebe34b96a6760ba63a65f3cd12078':
            launch_seconds = sample['end']-launched
            break
        if time.monotonic()-launched > 45:
            raise ValueError('Notes did not reach its original empty frame after Home tap')
        wait(.05)
    observe('empty')
    recorder.begin('show')
    tap(240,827); observe('editor', 5)
    def text_region():
        sample = probe.read()
        rgb = framebuffer.framebuffer_rgb(probe.dump.read_bytes())
        return sample, portrait_crop(b'P6\n864 480\n255\n'+rgb, (10,160,450,208))
    for label,x,y in (('Q',24,590),('e',119,590),('m',384,750),('u',312,590),('x',144,750),('Backspace',449,750)):
        if label == 'Backspace': observe('typed')
        _, before = text_region()
        started = time.monotonic()
        pointer(x,y,True); wait(.12); pointer(x,y,False)
        observed = None
        while time.monotonic()-started < 5:
            sample, pixels = text_region()
            changed = sum(before[i:i+3] != pixels[i:i+3] for i in range(0,len(pixels),3))
            if changed >= 70:
                observed = {'key':label, 'seconds':sample['end']-started, 'text_region_changed_pixels':changed}
                break
            wait(.025)
        if observed is None:
            raise ValueError('no observed text response to '+label)
        measurements.append(observed)
        wait(.28)
    observe('deleted')
    tap(55,825); observe('symbols')
    recorder.begin('hide-save')
    tap(384,70); observe('saved',3)
    recorder.begin('show-again')
    tap(240,827); observe('again',3)
    recorder.begin('hide-cancel')
    tap(90,70); wait(2)
    recorder.finish()
    capture('keyboard-cancelled')
    def swipe_back():
        pointer(0,420,True)
        for i in range(1,21): wait(.05); pointer(i*21,420,True)
        pointer(420,420,False)
    swipe_back()
    observe('returned',5)
    # Re-tap the Notes icon from Home: the original --single-instance chain
    # must raise the existing Notes window from the same boosted process
    # instead of starting a second instance (validated for both launcher
    # modes; the original mode also checks the boosted launcher state).
    tap(70,827)
    wait(8)
    command("printf '\\nN00_RESUME_BEGIN\\n'; sh /tmp/n00-shell-guest.sh keyboard-inspect; "
            "printf '\\nN00_RESUME_EXIT_%s\\n' $?", 'N00_RESUME_DONE')
    capture('keyboard-resumed')
    print('KEYBOARD: resumed', flush=True)
    # Both paths raise the Notes window again; return to Home for the
    # Calculator transition run that follows.
    swipe_back()
    wait(5)
    capture('keyboard-resume-home')
    result = {'scope':'QMP press to first changed guest RAM text region; includes 120 ms press and sampling overhead; not display latency or FPS',
              'notes_home_tap_to_empty_seconds':launch_seconds,
              'text_response':measurements, 'idle_cpu':idle_cpu}
    (out/'keyboard-timing.json').write_text(json.dumps(result,indent=2)+'\n')
    return result
