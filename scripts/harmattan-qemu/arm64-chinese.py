"""PR1.3 Simplified Chinese session, original fonts and Sogou Pinyin checks.

The resource digests and GConf selection match harmattan-native's
WITH_CHINESE build.  Everything here runs against a disposable QEMU guest;
the pixel pins are re-captured for this 480x864 QEMU display path and are not
copied from the 6T reference.
"""
import hashlib
import importlib.util
import json
import re
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
KEYBOARD_SPEC = importlib.util.spec_from_file_location('keyboard_for_chinese', SCRIPTS/'arm64-keyboard.py')
keyboard = importlib.util.module_from_spec(KEYBOARD_SPEC)
KEYBOARD_SPEC.loader.exec_module(keyboard)

# The first six entries are the files locked by harmattan-native's CHINESE
# table.  The remaining entries are the PR1.3 Simplified Chinese catalogs and
# the native Pinyin layout definition also included by its --chinese build.
RESOURCES = {
    'usr/lib/meego-imengines/drivers/words/libmeegosogou.so':
        'f15332eab15490b2daf40d68795dc09c91e40f599564b891eb4cabe3e95b82b5',
    'usr/share/fonts/nokia/MHei18030C5.ttf':
        '5514cb7f3c8b88419eca1a3de78aa06a07234182fd6705e622e8403967764fb5',
    'usr/share/l10n/meegotouch/essentials_zh.qm':
        '6ceef9970a0eef11b3686edfbfaafc3c19ffb279790a7a4eee8d48108af8bbf5',
    'usr/share/l10n/meegotouch/home_zh.qm':
        '1de605ab0ede20a6de491294feb2dd82ac0d72fd71f5d76a4da8eb81de4e298a',
    'usr/share/l10n/meegotouch/notes_zh.qm':
        'd0868888660f51343e178cb89f72f119894011bff533a29d12efc96d42e577bc',
    'usr/share/l10n/meegotouch/calendar_zh.qm':
        '30b03b91df702c7ffa6a1aaaf5a6c99571d4e4b809870451660556d342b7b92a',
    'usr/share/l10n/meegotouch/common_zh.qm':
        '5ce36a3929e6a4c1c62f4ee109721e9c3be1299dd31ac97792852ffac53c31e1',
    'usr/share/l10n/meegotouch/clock_zh.qm':
        '65d4f8e3c5a398e01bae1afc86dd9aa51cfe99469f7f61952812f076b24cf606',
    'usr/share/l10n/meegotouch/date-time_zh.qm':
        '5488c03d19acaa4077d3655d917a2a8bd9970888e6c96d1546383c7bded8788b',
    'usr/share/l10n/meegotouch/region_zh.qm':
        'faab3380703c92a5e419cb133ea121351745c3f8dbe598dfa844c9958e498a66',
    'usr/share/l10n/meegotouch/synchronization_zh.qm':
        '3013dc80a9e9838f2c6bae5ec565ae185e33b6f48da923174fb7afc1ca4df7d2',
    'usr/share/l10n/meegotouch/theme_zh.qm':
        'd2e509227189b807484394d1f71083e65603f7d6a2743df57cf24f29fa97ef3a',
    'usr/share/l10n/meegotouch/virtual-keyboard_zh.qm':
        '74b72382973db3abc2de8fff32eb42ca671152201ce78d356b329ac139f6ac7f',
    'usr/share/l10n/meegotouch/chinese-input_zh.qm':
        'd4b070ae15d6cc562f7ccd8b2ffa8642043698458605130cadf696d5a407435d',
    'usr/share/l10n/meegotouch/text-input-settings_zh.qm':
        '1efef719aeb23c7e05c751362b54b01f0dbf09f8509c0cdfa9ea38eafc32aba7',
    'usr/share/l10n/meegotouch/notification_zh.qm':
        'c98e9d850c7619ef1aada64f17d7cf5cfe12ebb04e999f19ae73f7e89ce60e5c',
    'usr/share/l10n/meegotouch/status_zh.qm':
        'fb82c225e8bc443aa1a006fac1c9775a1f976c507b40b03809a78d4bffd326c7',
    'usr/share/l10n/meegotouch/volume_zh.qm':
        '3272a671de7df894869f4863dae59822378bdb5d625fc709f41bf64aeb2c216c',
    'usr/share/meegotouch/virtual-keyboard/layouts/zh_cn_pinyin.xml':
        'd6e07597c897926006636a838d0d5ab339758ddd4c4e6d6a3ce8116cf73cf77d',
}
LAYOUTS = '[libmeego-keyboard.so,en_gb.xml,libmeego-keyboard.so,zh_cn_pinyin.xml]'
GCONF = {
    '/meegotouch/i18n/language': 'zh',
    '/meegotouch/i18n/lc_time': 'zh_CN',
    '/meegotouch/i18n/region': 'zh_CN',
    '/meegotouch/i18n/lc_numeric': 'zh_CN',
    '/meegotouch/i18n/lc_monetary': 'zh_CN',
    '/meegotouch/i18n/lc_collate': 'zh_CN',
    '/meegotouch/i18n/lc_timeformat24h': '24',
    '/meegotouch/inputmethods/onscreen/enabled': LAYOUTS,
}
ENV_PROCESSES = ('meegotouchhome', 'mcompositor', 'mthemedaemon', 'sysuid', 'meego-im-uiserver')
PINYIN_TEXT = '你好'
PINYIN_HEX = PINYIN_TEXT.encode().hex().upper()
STAGES = ('notes', 'layout_en', 'layout_zh', 'candidates', 'committed', 'saved', 'returned')
PHASES = ('bootstrap', 'theme', 'compositor', 'home', 'settled', 'final')

# QEMU portrait 480x864 touch positions.  Keys share the geometry of the
# English keyboard in the same 480-pixel-wide window: n, i, h, a, o spells
# "nihao".  The first candidate sits in the Pinyin word ribbon above the keys.
PINYIN_KEYS = ((335, 739), (359, 591), (287, 663), (47, 663), (407, 591))
CANDIDATE_TAP = (46, 507)
NOTES_TILE_TAP = (70, 827)
SAVE_TAP = (384, 70)

# Stable portrait regions (left, top, right, bottom) used for pixel evidence.
REGIONS = {
    'home': (0, 100, 480, 840),
    'notes_toolbar': (0, 36, 480, 110),
    'keyboard_en': (0, 550, 480, 864),
    'keyboard_zh': (0, 458, 480, 864),
    'candidate_strip': (0, 458, 480, 548),
    # Exclude the blinking caret at the right edge of the pinyin and committed
    # text.  These rows cover the complete composed text plus its underline.
    'typed_text': (0, 165, 81, 235),
    'committed_text': (0, 165, 69, 235),
    'saved_note': (0, 36, 480, 180),
}
# Filled from the reviewed QEMU Chinese run.  Absent keys are only described
# while the first capture is being reviewed, never accepted as a pass.
EXPECTED = {
    ('notes', 'home'): '6d3ec505e62a3bf50d48192c94837ff1d6f763c5609e110c16e338cb2bb4c107',
    ('notes', 'notes_toolbar'): 'b0835e70fcbcc3982e0c2af100ad40e479d41db266a0cc9303122cd514f75570',
    ('layout_zh', 'keyboard_zh'): '28b5ebe47ddd837346291a7ce961529a155e77c8b7d6bbbdbd29f51822792936',
    ('candidates', 'candidate_strip'): '556ccfbc305c42cc7d84845a2c83c21b39eb31fad3852e32f1f5283e787c6be3',
    ('candidates', 'typed_text'): 'd90d997e0aa8eb6a7407ddd88adb71b163612f2cad8dfcd12953e46038982f9f',
    ('committed', 'candidate_strip'): 'f90143d35328d1f0b48a90a57eca093e9da4d0c59aef0daf67a6e21e2cea4f7e',
    ('committed', 'committed_text'): '36c4ceff967b1824f77ad5632273a7bd1d1d85da7dad90a3c68f38923fd6c1c5',
    ('saved', 'saved_note'): '666d155a99fc7164d724184017e43ae098de0b6381039af7453929288257a397',
}
# Stable Home label/icon region (no status bar clock), pinned by the same run.
HOME_SHA = '6aa6415ec01fd25b4e5785448cd963a2dd9234a336b3e8a0780a27518bf0f1dc'
# Fresh English snapshot pin (no status bar clock) used by the profile
# on -> off regression to prove the previous session is restored.
ENGLISH_HOME_SHA = 'a9d02684ddfb124fd0b34f96c648462686f5cbebbf4f0fa61f4b2f2fd91b9298'
# Previous-preference seed used by the bounded profile regression.
SEEDED_LAYOUTS = '[libmeego-keyboard.so,en_gb.xml,libmeego-keyboard.so,ru.xml]'

# English layout on the same 480x864 keyboard was pinned by the existing
# arm64-keyboard regression; the first Pinyin frame must start from it.
ENGLISH_LAYOUT_SHA = keyboard.LAYOUT_RGB['editor']


def prepare():
    data = (SCRIPTS / 'chinese-guest.sh').read_bytes()
    return {'chinese-guest.sh': data}, {
        'helper_sha256': hashlib.sha256(data).hexdigest(),
        'resource_sha256': dict(RESOURCES),
        'layout_config': LAYOUTS,
        'pinyin_text': PINYIN_TEXT,
    }


def _block(data, begin, end, flags=re.S):
    lines = data.splitlines()
    if lines.count(begin) != 1 or lines.count(end) != 1:
        raise ValueError('missing or ambiguous Chinese evidence')
    matches = re.findall(begin + rb'\n(.*?)\n' + end, data, flags)
    if len(matches) != 1:
        raise ValueError('missing or ambiguous Chinese evidence')
    return matches[0]


def _unique(pattern, data, flags=re.M):
    matches = re.findall(pattern, data, flags)
    if len(matches) != 1:
        raise ValueError('missing or ambiguous Chinese evidence')
    return matches[0]


def validate_command_status(data, tag):
    """Require one zero exit status and one completion marker for a guest command.

    The completion marker is printed unconditionally so a failed command is
    still observable; the separate exit line is what rejects it.
    """
    data = data.replace(b'\r', b'')
    prefix = ('N00_CHINESE_COMMAND_EXIT_' + tag + '_').encode()
    exits = [line[len(prefix):] for line in data.splitlines() if line.startswith(prefix)]
    done = ('N00_CHINESE_COMMAND_DONE_' + tag).encode()
    if exits != [b'0'] or data.splitlines().count(done) != 1:
        raise ValueError('guest command %s did not report one zero exit' % tag)
    return True


def parse_gconf_session(data):
    """Parse the GConf effective values and persistent-store fingerprint."""
    data = data.replace(b'\r', b'')
    block = _block(data, rb'N00_GCONF_SESSION_BEGIN', rb'N00_GCONF_SESSION_END')
    private = _unique(rb'^N00_GCONF_PRIVATE_PATH ([01])$', block)
    values = {}
    store = {}
    for line in block.decode('utf-8', 'replace').splitlines():
        if line.startswith('N00_GCONF_PRIVATE_PATH '):
            continue
        match = re.fullmatch(r'N00_GCONF_VALUE (/[^=]+)=(.*)', line)
        if match:
            key, value = match.groups()
            if key in values:
                raise ValueError('duplicate GConf session value: ' + key)
            values[key] = value
            continue
        match = re.fullmatch(r'N00_GCONF_STORE_FILE ([0-9a-f]{32})  (.+)', line)
        if match:
            digest, path = match.groups()
            if path in store:
                raise ValueError('duplicate GConf store file: ' + path)
            store[path] = digest
            continue
        raise ValueError('unexpected GConf session line: ' + line)
    if set(values) != set(GCONF):
        raise ValueError('GConf session report did not include all session keys')
    return {'private_path': private == b'1', 'values': values, 'store_files': store}


def validate_state(data, *, expected_pids, require_notes=True):
    """Check the original locale, resources, font, environment and Sogou map.

    ``expected_pids`` must come from process evidence already validated by
    the caller (desktop shell report, System UI owner, Maliit and Notes), so
    an environment row cannot be satisfied by an unrelated process of the
    same name.
    """
    data = data.replace(b'\r', b'')
    block = _block(data, rb'N00_CHINESE_STATE_BEGIN', rb'N00_CHINESE_STATE_END')

    isolated = _unique(rb'^N00_CHINESE_GCONF_SOURCE_ISOLATED ([01])$', block)
    if isolated != b'1':
        raise ValueError('Chinese GConf overrides are not isolated from saved settings')

    gconf = _block(block, rb'N00_CHINESE_GCONF_BEGIN', rb'N00_CHINESE_GCONF_END')
    values = {}
    for line in gconf.decode('utf-8', 'replace').splitlines():
        if '=' not in line:
            raise ValueError('invalid Chinese GConf entry')
        key, value = line.split('=', 1)
        values[key] = value
    if values != GCONF:
        raise ValueError('Chinese GConf selection differs: %r' % (values,))

    locale = _block(block, rb'N00_CHINESE_LOCALE_BEGIN', rb'N00_CHINESE_LOCALE_END')
    lines = locale.decode('utf-8', 'replace').splitlines()
    if 'LANG=zh_CN' not in lines or 'LC_ALL=zh_CN' not in lines:
        raise ValueError('Chinese user locale was not applied')
    if any('Cannot set' in line for line in lines):
        raise ValueError('Chinese locale is not installed in the guest')
    available = _block(block, rb'N00_CHINESE_LOCALES_BEGIN', rb'N00_CHINESE_LOCALES_END')
    if 'zh_CN' not in available.decode('utf-8', 'replace').split():
        raise ValueError('zh_CN is absent from the guest locale archive')

    resources = _block(block, rb'N00_CHINESE_RESOURCE_BEGIN', rb'N00_CHINESE_RESOURCE_END')
    found = {}
    for line in resources.decode().splitlines():
        match = re.fullmatch(r'N00_CHINESE_RESOURCE (\S+) ([a-f0-9]{64})', line)
        if not match:
            raise ValueError('invalid Chinese resource line')
        found[match.group(1)] = match.group(2)
    if b'N00_CHINESE_RESOURCE_MISSING' in block or found != RESOURCES:
        raise ValueError('original Chinese resources were replaced or are incomplete')

    env = _block(block, rb'N00_CHINESE_ENV_BEGIN', rb'N00_CHINESE_ENV_END')
    processes = {}
    for line in env.decode().splitlines():
        match = re.fullmatch(r'N00_CHINESE_ENV (\S+) pid=(\d+) (LANG=\S*) (LC_ALL=\S*)', line)
        if not match:
            raise ValueError('invalid Chinese process environment line')
        processes.setdefault(match.group(1), []).append(
            (int(match.group(2)), match.group(3), match.group(4)))
    required = set(ENV_PROCESSES) | ({'notes'} if require_notes else set())
    if not isinstance(expected_pids, dict) or set(expected_pids) != required:
        raise ValueError('expected process identities differ from the Chinese probe')
    if (any(type(pid) is not int or pid <= 0 for pid in expected_pids.values())
            or len(set(expected_pids.values())) != len(expected_pids)):
        raise ValueError('expected process identities must be unique positive PIDs')
    if set(processes) != required:
        raise ValueError('Chinese process environment set differs')
    for name, expected_pid in expected_pids.items():
        rows = processes[name]
        if len(rows) != 1:
            raise ValueError('missing or duplicate Chinese environment row for ' + name)
        pid, lang, lc_all = rows[0]
        if pid != expected_pid:
            raise ValueError(f'{name} environment PID disagrees with verified identity')
        if lang != 'LANG=zh_CN' or lc_all != 'LC_ALL=zh_CN':
            raise ValueError(f'{name} pid {pid} kept a non-Chinese locale')

    font = _block(block, rb'N00_CHINESE_FONT_BEGIN', rb'N00_CHINESE_FONT_END').decode('utf-8', 'replace')
    font_lines = [line for line in font.splitlines() if line.strip()]
    matched = [line for line in font_lines
               if 'MHeiGB18030C' in line or 'MHei18030C5.ttf' in line]
    if not matched:
        raise ValueError('fontconfig could not address the original Chinese font')

    engine = _block(block, rb'N00_CHINESE_ENGINE_BEGIN', rb'N00_CHINESE_ENGINE_END')
    ime = _unique(rb'^N00_CHINESE_IME_PID (\d+)$', engine)
    mapped = _unique(rb'^N00_CHINESE_SOGOU_MAPPED ([01])$', engine)
    if mapped != b'1':
        raise ValueError('Sogou engine was not mapped in the original Maliit process')
    if int(ime) != expected_pids['meego-im-uiserver']:
        raise ValueError('Sogou mapping is not in the original input method process')
    return {'gconf': values, 'locale': [line for line in lines if line.startswith(('LANG=', 'LC_ALL='))],
            'resources': len(found), 'processes': {name: [row[0] for row in rows]
                                                   for name, rows in processes.items()},
            'font': matched[0], 'ime_pid': int(ime), 'sogou_mapped': True}


def finalize_result(functional_result, *, qemu_exit, phases, host_data, host_validator):
    """Set the final Pinyin verdict only after QEMU exit and host graphics checks.

    The functional result is data collected while the guest was alive.  A
    fault-injected nonzero exit, incomplete shell phase, or GPU fault/reject or
    incomplete worker teardown must keep the published result failed.
    """
    final = dict(functional_result)
    final['qemu_exit'] = qemu_exit
    final['phase_exits'] = {}
    final['host_graphics_clean'] = False
    final['passed'] = False
    try:
        final['phase_exits'] = {name: int(item['exit']) for name, item in phases.items()}
    except (AttributeError, KeyError, TypeError, ValueError):
        final['phase_exits'] = {}
    try:
        host = host_validator(host_data)
    except Exception as error:
        final['host_error'] = f'{type(error).__name__}: {error}'
    else:
        final['host'] = host
        final['host_graphics_clean'] = isinstance(host, dict) and host.get('clean') is True
    if final.get('functional_checks_passed') is not True:
        final['error'] = final.get('error') or 'Chinese functional checks did not pass'
    elif qemu_exit != 0:
        final['error'] = f'QEMU exited with status {qemu_exit}'
    elif set(final['phase_exits']) != set(PHASES):
        final['error'] = 'Chinese guest shell phases are incomplete'
    elif any(final['phase_exits'].values()):
        final['error'] = 'one or more Chinese guest shell phases failed'
    elif not final['host_graphics_clean']:
        final['error'] = final.get('host_error') or 'System UI host graphics were not clean'
    else:
        final['passed'] = True
    return final


def region_sha(raw_frame, region):
    left, top, right, bottom = REGIONS[region]
    return hashlib.sha256(keyboard.portrait_crop(raw_frame, (left, top, right, bottom))).hexdigest()


def describe_frames(frames):
    return {stage: {region: region_sha(frame, region) for region in REGIONS}
            for stage, frame in frames.items()}


def validate_notes(data, home, frames, *, expected_ime_pid=None, require_pixels=True,
                   launcher_mode='direct', launcher_pid=None):
    """Validate the real Notes/Pinyin stages, saved text and QEMU pixels."""
    data = data.replace(b'\r', b'')
    blocks = re.findall(rb'^N00_KEYBOARD_BEGIN_(\w+)\n(.*?)\nN00_KEYBOARD_DONE_\1$', data, re.M | re.S)
    if tuple(stage.decode() for stage, _ in blocks) != STAGES:
        raise ValueError('missing or reordered Chinese keyboard observations')
    notes_pid = None
    notes_window = None
    launcher_stages = {}
    for stage, block in blocks:
        raw_block = block
        if launcher_mode == 'original':
            launcher_blocks = keyboard.launcher.state_blocks(raw_block)
            if len(launcher_blocks) != 1:
                raise ValueError('missing launcher identity in Chinese Notes observation')
            block = keyboard.launcher.strip_state(raw_block)
        if block.split(b'\n').count(b'N00_X11_INSPECT_OK') != 1:
            raise ValueError('X11 inspection incomplete in Chinese Notes observation')
        if _unique(rb'^N00_KEYBOARD_EXIT_' + stage + rb'_(\d+)$', block) != b'0':
            raise ValueError('Chinese Notes inspector failed: ' + stage.decode())
        pid = _unique(rb'^N00_NOTES_PID ([1-9]\d*)$', block)
        process = _unique(rb'^Name:\s*notes\nState:\s*([RSD])[^\n]*\nTgid:\s*(\d+)\nPid:\s*(\d+)\nPPid:\s*(\d+)\nTracerPid:\s*0\nUid:\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\n', block)
        if process[1:3] != (pid, pid) or process[4:] != (b'29999',) * 4:
            raise ValueError('Notes identity or UID changed in Chinese run')
        if _unique(rb'^([a-f0-9]{32})  /usr/bin/notes$', block).decode() != keyboard.NOTES_MD5:
            raise ValueError('original Notes binary was replaced')
        expected_exe_md5 = (keyboard.launcher.APPLAUNCHERD_MD5 if launcher_mode == 'original'
                            else keyboard.NOTES_MD5)
        if _unique(rb'^([a-f0-9]{32})  /proc/' + pid + rb'/exe$', block).decode() != expected_exe_md5:
            raise ValueError('Notes executable was replaced')
        if launcher_mode == 'original':
            ppid = int(process[3])
            if ppid != launcher_pid:
                raise ValueError('boosted Notes is not owned by original applauncherd')
            launcher_stages[stage.decode()] = keyboard.launcher.validate_app_block(
                raw_block, 'notes', app_pid=int(pid), home_pid=home['pids']['meegotouchhome'],
                daemon_pid=launcher_pid)
        if notes_pid is not None and pid != notes_pid:
            raise ValueError('Notes did not keep one instance in Chinese run')
        notes_pid = pid
        if b'QT_IM_MODULE=MInputContext\n' not in block or b'N00_NOTES_INPUT_CONTEXT_MAPPED\n' not in block:
            raise ValueError('Notes input context missing in Chinese run')
        expected = [PINYIN_HEX.encode()] if stage in (b'saved', b'returned') else []
        rows = re.findall(rb'^N00_NOTES_TEXT_HEX ([A-F0-9]*)$', block, re.M)
        if rows != expected or int(_unique(rb'^N00_NOTES_COUNT (\d+)$', block)) != len(expected):
            raise ValueError('Chinese Notes database contents are wrong at ' + stage.decode())
        active = _unique(rb'^N00_X11_ACTIVE id=([a-f0-9]{8})$', block)
        window = keyboard.mapped_notes_window(block, pid)
        if stage == b'returned':
            if active.decode() != home['home_window']:
                raise ValueError('Chinese Pinyin workflow did not return to Home')
        elif window != active:
            raise ValueError('original Notes window is not focused in Chinese run')
        if not re.search(rb'^N00_X11_WINDOW id=' + window + rb' map=2 geometry=864x480\+0\+0 pid=' + pid + rb' class=' + keyboard.NOTES_CLASS_HEX + rb'$', block, re.M):
            raise ValueError('original Notes window geometry changed in Chinese run')
        keyboard.validate_notes_stacking(block, home['home_window'], window, active)
        if notes_window is not None and window.decode() != notes_window:
            raise ValueError('Notes window changed during the Chinese Pinyin workflow')
        notes_window = window.decode()
    if launcher_mode == 'original':
        keyboard.launcher.validate_audit_history(
            [(stage.decode(), launcher_stages[stage.decode()]) for stage, _ in blocks],
            'notes', app_pid=int(notes_pid))
    if set(frames) != set(STAGES):
        raise ValueError('incomplete Chinese Pinyin frames')

    described = describe_frames(frames)
    if require_pixels:
        for (stage, region), expected in EXPECTED.items():
            if described[stage][region] != expected:
                raise ValueError('Chinese pixel pin differs: %s/%s' % (stage, region))
    if region_sha(frames['layout_en'], 'keyboard_en') != ENGLISH_LAYOUT_SHA:
        raise ValueError('Chinese session did not start from the original English layout')
    if region_sha(frames['layout_zh'], 'keyboard_zh') == region_sha(frames['layout_en'], 'keyboard_en'):
        raise ValueError('Pinyin swipe did not change the keyboard layout')
    if region_sha(frames['candidates'], 'candidate_strip') == region_sha(frames['layout_zh'], 'candidate_strip'):
        raise ValueError('typing pinyin produced no candidate strip')
    if region_sha(frames['committed'], 'candidate_strip') == region_sha(frames['candidates'], 'candidate_strip'):
        raise ValueError('selecting a candidate did not clear the Pinyin list')
    result = {'notes_pid': int(notes_pid), 'saved_text': PINYIN_TEXT,
            'database_read_only': True, 'same_instance': True,
            'stages': list(STAGES), 'pixel_pins': len(EXPECTED),
            'frames': described, 'launcher_mode': launcher_mode}
    if launcher_mode == 'original':
        result['launcher_stages'] = launcher_stages
    return result


def run_probe(qmp, serial, wait_line, capture, display, rotation, out, drain):
    """Drive the original Notes/Maliit touch path through a pinyin commit."""
    if rotation != 270:
        raise ValueError('Pinyin probe requires upright portrait')

    def command(text, tag):
        marker = f'N00_CHINESE_COMMAND_DONE_{tag}'
        serial.sendall((text + "; chinese_rc=$?; "
                        f"printf '\\nN00_CHINESE_COMMAND_EXIT_{tag}_%s\\n' \"$chinese_rc\"; "
                        f"printf '\\n{marker}\\n'\n").encode())
        wait_line(marker.encode())
        validate_command_status((out / 'serial.log').read_bytes(), tag)

    def wait(seconds):
        drain(seconds)

    def pointer(x, y, down):
        qmp.call('input-send-event', {'events': [
            {'type': 'abs', 'data': {'axis': 'x', 'value': round(x * 32767 / 479)}},
            {'type': 'abs', 'data': {'axis': 'y', 'value': round(y * 32767 / 863)}},
            {'type': 'btn', 'data': {'button': 'left', 'down': down}}]})

    def tap(x, y):
        pointer(x, y, True); wait(.12); pointer(x, y, False); wait(.28)

    def swipe(x, y, dx, dy, steps=13, delay=.021):
        pointer(x, y, True); wait(.03)
        for step in range(1, steps + 1):
            wait(delay)
            pointer(round(x + dx * step / steps), round(y + dy * step / steps), True)
        pointer(x + dx, y + dy, False); wait(.4)

    def observe(stage, delay=1.5):
        wait(delay)
        # Keep the keyboard block markers for Notes validation and make the
        # wrapper capture the inspector's own status before returning.
        text = ("printf '\\nN00_KEYBOARD_BEGIN_%s\\n'; sh /tmp/n00-shell-guest.sh keyboard-inspect; "
                "chinese_rc=$?; printf '\\nN00_KEYBOARD_EXIT_%s_%%s\\nN00_KEYBOARD_DONE_%s\\n' "
                "\"$chinese_rc\"; (exit \"$chinese_rc\")")
        command(text % (stage, stage, stage), 'inspect-' + stage)
        capture('pinyin-' + stage)
        print('PINYIN: ' + stage, flush=True)

    command('sh /tmp/n00-shell-guest.sh keyboard-prepare', 'prepare')
    # The real, partially visible Notes icon at Home's bottom edge.
    tap(*NOTES_TILE_TAP)
    command('sh /tmp/n00-shell-guest.sh chinese-wait-notes', 'wait-notes')
    wait(7)
    observe('notes')
    # Tap the empty note body to raise the original keyboard. The English
    # layout remains the first enabled entry until the horizontal swipe.
    tap(240, 827)
    wait(6)
    observe('layout_en')
    swipe(473, 663, -440, 0)
    wait(3)
    observe('layout_zh')
    for x, y in PINYIN_KEYS:
        tap(x, y)
        wait(.45)
    wait(2)
    observe('candidates')
    tap(*CANDIDATE_TAP)
    wait(2.5)
    observe('committed')
    tap(*SAVE_TAP)
    wait(4)
    observe('saved')
    # Right-edge inward swipe returns from Notes to the original Home.
    pointer(0, 420, True)
    for index in range(1, 21):
        wait(.05)
        pointer(index * 21, 420, True)
    pointer(420, 420, False)
    wait(5)
    observe('returned')
    command('sh /tmp/n00-shell-guest.sh chinese-state', 'state')
    frames = {stage: display.native_ppm((out / ('pinyin-' + stage + '.ppm')).read_bytes(), rotation)
              for stage in STAGES}
    described = describe_frames(frames)
    (out / 'chinese-frames.json').write_text(json.dumps(described, indent=2) + '\n')
    return {'scope': 'QMP touch -> original MTEV/Maliit/Sogou -> real Notes save; '
                     'pixel pins are QEMU 480x864 references, not 6T timing or FPS',
            'keys': 'nihao', 'candidate': PINYIN_TEXT, 'stages': list(STAGES),
            'frame_sha256': described}
