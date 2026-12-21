import importlib.util
from pathlib import Path
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('chinese', SCRIPTS/'arm64-chinese.py')
CHINESE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHINESE)
KEYBOARD = CHINESE.keyboard
HOME = {'home_window': '00000010'}
EXPECTED_PIDS = {
    'meegotouchhome': 333,
    'mcompositor': 277,
    'mthemedaemon': 249,
    'sysuid': 287,
    'meego-im-uiserver': 405,
    'notes': 400,
}
UI_SPEC = importlib.util.spec_from_file_location('systemui_for_chinese', SCRIPTS/'arm64-systemui.py')
SYSTEMUI = importlib.util.module_from_spec(UI_SPEC)
UI_SPEC.loader.exec_module(SYSTEMUI)


def process(pid=400):
    return (f'Name:\tnotes\nState:\tS (sleeping)\nTgid:\t{pid}\nPid:\t{pid}\n'
            f'PPid:\t1\nTracerPid:\t0\nUid:\t29999\t29999\t29999\t29999\n')


def state(notes=True):
    gconf = '\n'.join(f'{key}={value}' for key, value in CHINESE.GCONF.items())
    resources = '\n'.join(f'N00_CHINESE_RESOURCE {path} {digest}'
                          for path, digest in sorted(CHINESE.RESOURCES.items()))
    envs = [f'N00_CHINESE_ENV {name} pid={EXPECTED_PIDS[name]} LANG=zh_CN LC_ALL=zh_CN'
            for name in CHINESE.ENV_PROCESSES]
    if notes:
        envs.append('N00_CHINESE_ENV notes pid=400 LANG=zh_CN LC_ALL=zh_CN')
    return ('\nN00_CHINESE_STATE_BEGIN\n'
            'N00_CHINESE_GCONF_SOURCE_ISOLATED 1\n'
            'N00_CHINESE_GCONF_BEGIN\n' + gconf + '\nN00_CHINESE_GCONF_END\n'
            'N00_CHINESE_LOCALE_BEGIN\nLANG=zh_CN\nLC_ALL=zh_CN\nLC_CTYPE="zh_CN"\nN00_CHINESE_LOCALE_END\n'
            'N00_CHINESE_LOCALES_BEGIN\nC zh_CN zh_CN.utf8 \nN00_CHINESE_LOCALES_END\n'
            'N00_CHINESE_RESOURCE_BEGIN\n' + resources + '\nN00_CHINESE_RESOURCE_END\n'
            'N00_CHINESE_ENV_BEGIN\n' + '\n'.join(envs) + '\nN00_CHINESE_ENV_END\n'
            'N00_CHINESE_FONT_BEGIN\n'
            'MHei18030C5|/usr/share/fonts/nokia/MHei18030C5.ttf\n'
            'MHei18030C5|/usr/share/fonts/nokia/MHei18030C5.ttf\n'
            'N00_CHINESE_FONT_END\n'
            'N00_CHINESE_ENGINE_BEGIN\n'
            f'N00_CHINESE_IME_PID {EXPECTED_PIDS["meego-im-uiserver"]}\nN00_CHINESE_SOGOU_MAPPED 1\n'
            'N00_CHINESE_ENGINE_END\nN00_CHINESE_STATE_END\n').encode()


def validate(data, *, require_notes=True):
    return CHINESE.validate_state(data, expected_pids=EXPECTED_PIDS, require_notes=require_notes)


def host_log():
    lines = [b'N00_GLES connect client=0 abi=1']
    for client in (1, 2, 3):
        lines += [f'N00_GLES connect client={client} abi=2'.encode(),
                  f'N00_GLES current client={client} es=2 renderer=Apple Test GPU'.encode()]
    lines += [b'N00_GLES terminate client=1 released=1 backend=retained',
              b'N00_GLES terminate client=1 rejected=bad-display']
    lines += [f'N00_GLES disconnect client={c}'.encode() for c in (1, 2, 3, 0)]
    lines += [b'N00_GLES render compiles=9 links=6 uploads=108 draws=454 rejects=0',
              b'N00_GLES summary calls=12201 swaps=131 faults=0 workers=joined']
    return b'\n'.join(lines) + b'\n'


def phase_exits(value=0):
    return {name: {'exit': value} for name in CHINESE.PHASES}


def gconf_session(values=None, store=None, private=False):
    values = CHINESE.GCONF if values is None else values
    store = {'/etc/osso-af-init/gconf-dir/meegotouch/i18n/%gconf.xml': 'a' * 32} if store is None else store
    lines = ['N00_GCONF_SESSION_BEGIN', 'N00_GCONF_PRIVATE_PATH ' + ('1' if private else '0')]
    lines += [f'N00_GCONF_VALUE {key}={value}' for key, value in values.items()]
    lines += [f'N00_GCONF_STORE_FILE {digest}  {path}' for path, digest in store.items()]
    lines += ['N00_GCONF_SESSION_END']
    return ('\n' + '\n'.join(lines) + '\n').encode()


def stage_block(stage, notes_pid=400):
    saved = stage in ('saved', 'returned')
    active = HOME['home_window'] if stage == 'returned' else '00000020'
    text = (f'\nN00_KEYBOARD_BEGIN_{stage}\nN00_NOTES_PID {notes_pid}\n' + process(notes_pid) +
            f'{KEYBOARD.NOTES_MD5}  /usr/bin/notes\n' +
            f'{KEYBOARD.NOTES_MD5}  /proc/{notes_pid}/exe\n' +
            'QT_IM_MODULE=MInputContext\nN00_NOTES_INPUT_CONTEXT_MAPPED\n' +
            f'N00_X11_ACTIVE id={active}\nN00_X11_CLIENTS ' +
            ('00000020,00000010\n' if stage == 'returned' else '00000010,00000020\n') +
            f'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 pid={notes_pid} '
            'class=6e6f746573004e6f74657300\n')
    if saved:
        text += f'N00_NOTES_TEXT_HEX {CHINESE.PINYIN_HEX}\n'
    text += (f'N00_NOTES_COUNT {int(saved)}\nN00_X11_INSPECT_OK\nN00_KEYBOARD_EXIT_{stage}_0\n'
             f'N00_KEYBOARD_DONE_{stage}\n')
    return text


def notes():
    return ''.join(stage_block(stage) for stage in CHINESE.STAGES).encode()


def frames():
    output = {}
    for index, stage in enumerate(CHINESE.STAGES):
        value = 20 + index * 15
        output[stage] = b'P6\n864 480\n255\n' + bytes([value]) * (864 * 480 * 3)
    return output


class ChineseStateTests(unittest.TestCase):
    def test_original_locale_resources_font_environment_and_sogou(self):
        result = validate(state())
        self.assertEqual(result['resources'], len(CHINESE.RESOURCES))
        self.assertEqual(result['gconf']['/meegotouch/i18n/language'], 'zh')
        self.assertEqual(result['gconf']['/meegotouch/inputmethods/onscreen/enabled'], CHINESE.LAYOUTS)
        self.assertTrue(result['sogou_mapped'])
        self.assertEqual(result['ime_pid'], 405)
        self.assertIn('MHei18030C5.ttf', result['font'])
        self.assertEqual(result['processes']['meegotouchhome'], [333])
        self.assertEqual(result['processes']['sysuid'], [287])
        self.assertEqual(result['processes']['meego-im-uiserver'], [405])
        self.assertEqual(result['processes']['notes'], [400])

    def test_native_locked_six_resources_are_pinned(self):
        locked = {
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
        }
        for path, digest in locked.items():
            self.assertEqual(CHINESE.RESOURCES[path], digest)

    def test_wrong_language_or_layout_is_rejected(self):
        for old, new in (('/meegotouch/i18n/language=zh', '/meegotouch/i18n/language=en'),
                         ('/meegotouch/i18n/lc_time=zh_CN', '/meegotouch/i18n/lc_time=en_US.UTF-8'),
                         ('/meegotouch/i18n/region=zh_CN', '/meegotouch/i18n/region=US'),
                         (CHINESE.LAYOUTS, '[libmeego-keyboard.so,en_gb.xml]')):
            with self.subTest(new=new):
                with self.assertRaises(ValueError):
                    validate(state().replace(old.encode(), new.encode()))

    def test_missing_replaced_or_mismatched_resources_fail(self):
        text = state()
        missing = text.replace(b'N00_CHINESE_RESOURCE usr/share/fonts/nokia/MHei18030C5.ttf ' +
                               CHINESE.RESOURCES['usr/share/fonts/nokia/MHei18030C5.ttf'].encode() + b'\n',
                               b'N00_CHINESE_RESOURCE_MISSING usr/share/fonts/nokia/MHei18030C5.ttf\n')
        changed = text.replace(CHINESE.RESOURCES['usr/share/l10n/meegotouch/home_zh.qm'].encode(),
                               b'0' * 64)
        truncated = text.replace(
            b'N00_CHINESE_RESOURCE usr/share/l10n/meegotouch/volume_zh.qm ' +
            CHINESE.RESOURCES['usr/share/l10n/meegotouch/volume_zh.qm'].encode() + b'\n', b'')
        for bad in (missing, changed, truncated):
            with self.assertRaises(ValueError):
                validate(bad)

    def test_locale_environment_and_font_are_required(self):
        for old, new in ((b'LC_ALL=zh_CN\nLC_CTYPE', b'LC_ALL=C\nLC_CTYPE'),
                         (b'C zh_CN zh_CN.utf8', b'C en_US en_US.utf8'),
                         (b'LANG=zh_CN\nLC_ALL=zh_CN\nLC_CTYPE', b'LANG=C\nLC_ALL=C\nLC_CTYPE'),
                         (b'N00_CHINESE_ENV mcompositor pid=277 LANG=zh_CN LC_ALL=zh_CN',
                          b'N00_CHINESE_ENV mcompositor pid=277 LANG=C LC_ALL=C')):
            with self.subTest(new=new):
                text = state().replace(old, new, 1)
                with self.assertRaises(ValueError):
                    validate(text)
        font = state().replace(b'MHei18030C5|/usr/share/fonts/nokia/MHei18030C5.ttf',
                               b'DejaVu Sans|/usr/share/fonts/dejavu/DejaVuSans.ttf')
        with self.assertRaises(ValueError):
            validate(font)

    def test_sogou_mapping_must_belong_to_the_original_ime(self):
        self.assertEqual(validate(state())['ime_pid'], 405)
        for bad in (state().replace(b'N00_CHINESE_SOGOU_MAPPED 1', b'N00_CHINESE_SOGOU_MAPPED 0'),
                    state().replace(b'N00_CHINESE_IME_PID 405', b'N00_CHINESE_IME_PID 370'),
                    state().replace(b'N00_CHINESE_IME_PID 405', b'N00_CHINESE_IME_PID absent')):
            with self.assertRaises(ValueError):
                validate(bad)
        with self.assertRaises(ValueError):
            validate(state(notes=False), require_notes=True)

    def test_state_block_must_be_unique(self):
        with self.assertRaises(ValueError):
            validate(state() + state())
        with self.assertRaises(ValueError):
            validate(b'no Chinese state here')

    def test_environment_rows_match_verified_process_pids(self):
        # Changing only one environment PID must fail even when the engine
        # mapping and Notes database evidence still carry the verified PIDs.
        for name in ('meegotouchhome', 'mcompositor', 'mthemedaemon', 'sysuid',
                     'meego-im-uiserver', 'notes'):
            old = f'N00_CHINESE_ENV {name} pid={EXPECTED_PIDS[name]} '.encode()
            new = f'N00_CHINESE_ENV {name} pid=888 '.encode()
            with self.subTest(name=name):
                self.assertIn(old, state())
                with self.assertRaises(ValueError):
                    validate(state().replace(old, new, 1))
        with self.assertRaises(ValueError):
            CHINESE.validate_state(state(), expected_pids={
                **EXPECTED_PIDS, 'meego-im-uiserver': 402})
        with self.assertRaises(ValueError):
            CHINESE.validate_state(state(), expected_pids={
                **EXPECTED_PIDS, 'sysuid': EXPECTED_PIDS['meegotouchhome']})
        duplicate = state().replace(
            b'N00_CHINESE_ENV notes pid=400 LANG=zh_CN LC_ALL=zh_CN\n',
            b'N00_CHINESE_ENV notes pid=400 LANG=zh_CN LC_ALL=zh_CN\n' * 2)
        missing = state().replace(b'N00_CHINESE_ENV sysuid pid=287 LANG=zh_CN LC_ALL=zh_CN\n', b'')
        extra = state().replace(
            b'N00_CHINESE_ENV_END', b'N00_CHINESE_ENV other pid=999 LANG=zh_CN LC_ALL=zh_CN\nN00_CHINESE_ENV_END')
        for bad in (duplicate, missing, extra):
            with self.assertRaises(ValueError):
                validate(bad)
        without_notes = {name: pid for name, pid in EXPECTED_PIDS.items() if name != 'notes'}
        with self.assertRaises(ValueError):
            CHINESE.validate_state(state(), expected_pids=without_notes)

    def test_private_gconf_source_must_be_isolated(self):
        self.assertTrue(validate(state()))
        with self.assertRaises(ValueError):
            validate(state().replace(b'N00_CHINESE_GCONF_SOURCE_ISOLATED 1',
                                     b'N00_CHINESE_GCONF_SOURCE_ISOLATED 0'))
        with self.assertRaises(ValueError):
            validate(state().replace(b'N00_CHINESE_GCONF_SOURCE_ISOLATED 1\n', b''))


class ChineseGuestScriptTests(unittest.TestCase):
    def test_private_gconf_session_is_cleaned_on_exit_and_next_boot(self):
        guest = (SCRIPTS / 'chinese-guest.sh').read_text()
        bootstrap = (SCRIPTS / 'diagnose-shell-guest.sh').read_text()
        self.assertIn("chinese_gconf_home=/tmp/n00-chinese-gconf", guest)
        self.assertIn("chinese_gconf_marker='# N00_CHINESE_SESSION_GCONF'", guest)
        self.assertIn('xml:readwrite:%s/.gconf', guest)
        self.assertIn('/root/.gconf.path', guest)
        self.assertIn('chinese_gconf_cleanup()', guest)
        self.assertIn('N00_CHINESE_GCONF_SOURCE_ISOLATED 1', guest)
        self.assertIn('chinese-cleanup)', bootstrap)
        self.assertIn("'# N00_CHINESE_SESSION_GCONF'", bootstrap)
        self.assertIn('rm -f /root/.gconf.path', bootstrap)
        # The gconfd $(HOME) expansion ignores HOME for this root daemon; the
        # marked path file under /root is what selects the private source.
        self.assertIn('xml:readwrite:${chinese_gconf_home}/', guest)


class ChineseGConfSessionTests(unittest.TestCase):
    def test_effective_values_and_persistent_store_fingerprint(self):
        parsed = CHINESE.parse_gconf_session(gconf_session())
        self.assertEqual(parsed['values'], CHINESE.GCONF)
        self.assertFalse(parsed['private_path'])
        self.assertEqual(parsed['store_files'],
                         {'/etc/osso-af-init/gconf-dir/meegotouch/i18n/%gconf.xml': 'a' * 32})
        private = CHINESE.parse_gconf_session(gconf_session(private=True))
        self.assertTrue(private['private_path'])
        empty = CHINESE.parse_gconf_session(gconf_session(values={
            **CHINESE.GCONF, '/meegotouch/i18n/lc_time': ''}))
        self.assertEqual(empty['values']['/meegotouch/i18n/lc_time'], '')

    def test_missing_duplicate_or_unexpected_session_evidence_fails(self):
        good = gconf_session()
        for bad in (b'',
                    good + b'N00_GCONF_SESSION_END\n',
                    good + good,
                    good.replace(b'N00_GCONF_VALUE /meegotouch/i18n/language=zh\n', b''),
                    good.replace(b'N00_GCONF_VALUE /meegotouch/i18n/language=zh\n',
                                 b'N00_GCONF_VALUE /meegotouch/i18n/language=zh\n' * 2),
                    good.replace(b'N00_GCONF_PRIVATE_PATH 0', b'N00_GCONF_PRIVATE_PATH 1\nN00_GCONF_PRIVATE_PATH 0'),
                    good.replace(b'N00_GCONF_STORE_FILE ' + b'a' * 32,
                                 b'N00_GCONF_STORE_FILE ' + b'g' * 32),
                    good.replace(b'N00_GCONF_SESSION_BEGIN\n',
                                 b'N00_GCONF_SESSION_BEGIN\nextra\n')):
            with self.subTest(bad=bad[:80]):
                with self.assertRaises(ValueError):
                    CHINESE.parse_gconf_session(bad)


class ChineseCommandStatusTests(unittest.TestCase):
    def test_completion_marker_after_failed_wait_is_rejected(self):
        failed = (b'N00_CHINESE_COMMAND_EXIT_wait-notes_1\n'
                  b'N00_CHINESE_COMMAND_DONE_wait-notes\n')
        with self.assertRaises(ValueError):
            CHINESE.validate_command_status(failed, 'wait-notes')
        failed_after = (b'N00_CHINESE_COMMAND_DONE_wait-notes\n'
                        b'N00_CHINESE_COMMAND_EXIT_wait-notes_1\n')
        with self.assertRaises(ValueError):
            CHINESE.validate_command_status(failed_after, 'wait-notes')

    def test_exactly_one_zero_status_and_completion_marker(self):
        good = (b'N00_CHINESE_COMMAND_EXIT_prepare_0\n'
                b'N00_CHINESE_COMMAND_DONE_prepare\n')
        self.assertTrue(CHINESE.validate_command_status(good, 'prepare'))
        for bad in (good.replace(b'EXIT_prepare_0', b'EXIT_prepare_2'),
                    good + good,
                    good.replace(b'EXIT_prepare_0', b'EXIT_other_0'),
                    good.replace(b'DONE_prepare', b'DONE_other'),
                    good + b'N00_CHINESE_COMMAND_EXIT_prepare_0\n',
                    b''):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    CHINESE.validate_command_status(bad, 'prepare')


class ChineseFinalResultTests(unittest.TestCase):
    def functional(self):
        return {'functional_checks_passed': True,
                'notes': {'saved_text': CHINESE.PINYIN_TEXT},
                'home_frames': {'content_equal': True}}

    def finalize(self, *, qemu_exit=0, phases=None, host=None, functional=None):
        return CHINESE.finalize_result(
            functional if functional is not None else self.functional(),
            qemu_exit=qemu_exit, phases=phases if phases is not None else phase_exits(),
            host_data=host_log() if host is None else host,
            host_validator=SYSTEMUI.validate_host)

    def test_success_requires_clean_exit_phases_and_strict_host_gpu(self):
        result = self.finalize()
        self.assertTrue(result['passed'])
        self.assertTrue(result['host_graphics_clean'])
        self.assertEqual(result['qemu_exit'], 0)
        self.assertEqual(result['phase_exits'], {name: 0 for name in CHINESE.PHASES})
        self.assertEqual(result['host']['faults'], 0)
        self.assertEqual(result['host']['workers_joined'], True)

    def test_nonzero_exit_keeps_result_failed(self):
        result = self.finalize(qemu_exit=17)
        self.assertFalse(result['passed'])
        self.assertEqual(result['qemu_exit'], 17)
        self.assertIn('17', result['error'])
        self.assertTrue(result['host_graphics_clean'])

    def test_failed_or_incomplete_shell_phase_keeps_result_failed(self):
        result = self.finalize(phases=phase_exits(1))
        self.assertFalse(result['passed'])
        self.assertIn('phase', result['error'])
        incomplete = {name: {'exit': 0} for name in CHINESE.PHASES[:-1]}
        result = self.finalize(phases=incomplete)
        self.assertFalse(result['passed'])

    def test_gpu_fault_or_rejection_keeps_result_failed(self):
        for old, new in ((b'faults=0', b'faults=1'), (b'rejects=0', b'rejects=1')):
            with self.subTest(new=new):
                result = self.finalize(host=host_log().replace(old, new))
                self.assertFalse(result['passed'])
                self.assertFalse(result['host_graphics_clean'])
                self.assertIn('host_error', result)

    def test_missing_worker_teardown_keeps_result_failed(self):
        for data in (host_log().replace(b'N00_GLES disconnect client=0\n', b''),
                     host_log().replace(b'workers=joined', b'workers=pending'),
                     host_log().replace(b'N00_GLES disconnect client=2\n', b'')):
            with self.subTest(data=data[-100:]):
                result = self.finalize(host=data)
                self.assertFalse(result['passed'])
                self.assertFalse(result['host_graphics_clean'])
                self.assertIn('host_error', result)

    def test_functional_failure_stays_failed_even_with_clean_host(self):
        result = self.finalize(functional={'functional_checks_passed': False})
        self.assertFalse(result['passed'])
        failed = self.functional()
        failed['functional_checks_passed'] = False
        result = self.finalize(functional=failed)
        self.assertFalse(result['passed'])


class ChinesePinyinTests(unittest.TestCase):
    def pins(self, images):
        return {('layout_zh', 'keyboard_zh'): CHINESE.region_sha(images['layout_zh'], 'keyboard_zh'),
                ('candidates', 'typed_text'): CHINESE.region_sha(images['candidates'], 'typed_text')}

    def validate(self, data, images, *, pins=None):
        baseline = frames()
        with mock.patch.object(CHINESE, 'EXPECTED', pins if pins is not None else self.pins(baseline)), \
             mock.patch.object(CHINESE, 'ENGLISH_LAYOUT_SHA',
                               CHINESE.region_sha(baseline['layout_en'], 'keyboard_en')):
            return CHINESE.validate_notes(data, HOME, images)

    def test_type_commit_save_and_database_text(self):
        images = frames()
        result = self.validate(notes(), images)
        self.assertEqual(result['saved_text'], '你好')
        self.assertEqual(result['stages'], list(CHINESE.STAGES))
        self.assertEqual(len(result['frames']), len(CHINESE.STAGES))
        self.assertEqual(result['pixel_pins'], 2)

    def test_real_chinese_text_and_counts_are_required(self):
        images = frames()
        for old, new in ((CHINESE.PINYIN_HEX.encode(), b'51656D75'),
                         (f'N00_NOTES_TEXT_HEX {CHINESE.PINYIN_HEX}\n'.encode(), b''),
                         (b'N00_NOTES_COUNT 1', b'N00_NOTES_COUNT 0'),
                         (b'QT_IM_MODULE=MInputContext', b'QT_IM_MODULE='),
                         (b'N00_NOTES_INPUT_CONTEXT_MAPPED', b'')):
            with self.subTest(new=new):
                with self.assertRaises(ValueError):
                    self.validate(notes().replace(old, new), images)

    def test_stage_order_identity_and_home_return(self):
        images = frames()
        for bad in (b''.join(stage_block(s).encode() for s in CHINESE.STAGES[:-1]),
                    notes().replace(b'N00_KEYBOARD_BEGIN_candidates\n', b'N00_KEYBOARD_BEGIN_committed\n'),
                    notes().replace(b'N00_X11_ACTIVE id=00000010', b'N00_X11_ACTIVE id=00000020', 1),
                    notes().replace(b'N00_NOTES_PID 400\n', b'N00_NOTES_PID 401\n', 1),
                    notes().replace(b'N00_X11_WINDOW id=00000020 map=2',
                                    b'N00_X11_WINDOW id=00000020 map=0', 1),
                    notes().replace(b'N00_KEYBOARD_EXIT_saved_0', b'N00_KEYBOARD_EXIT_saved_1')):
            with self.subTest(bad=bad[:60]):
                with self.assertRaises(ValueError):
                    self.validate(bad, images)

    def test_x11_completion_marker_and_mapped_window_count(self):
        images = frames()
        # The saved text stays intact in both faults; only the X11 evidence
        # differs, so the completion marker itself must be required exactly once.
        for bad in (notes().replace(b'N00_X11_INSPECT_OK\n', b'', 1),
                    notes().replace(b'N00_X11_INSPECT_OK\n',
                                    b'N00_X11_INSPECT_OK\nN00_X11_INSPECT_OK\n', 1)):
            with self.subTest(bad=bad[:60]):
                with self.assertRaisesRegex(ValueError, 'X11 inspection incomplete'):
                    self.validate(bad, images)
        base_block = (b'N00_X11_CLIENTS 00000010,00000020\n'
                      b'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 pid=400 class=6e6f746573004e6f74657300\n')
        for geometry in ('854x480+0+0', '864x480+-8+0', '864x480+0+-8'):
            with self.subTest(geometry=geometry):
                duplicate = notes().replace(
                    base_block,
                    b'N00_X11_CLIENTS 00000010,00000020,00000030\n'
                    b'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 pid=400 class=6e6f746573004e6f74657300\n' +
                    f'N00_X11_WINDOW id=00000030 map=2 geometry={geometry} '
                    'pid=400 class=6e6f746573004e6f74657300\n'.encode(), 1)
                with self.assertRaisesRegex(ValueError, 'duplicate Notes window'):
                    self.validate(duplicate, images)
        helper = notes().replace(
            b'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 pid=400 class=6e6f746573004e6f74657300\n',
            b'N00_X11_WINDOW id=00000030 map=0 geometry=432x192+-8+0 pid=400 class=6e6f746573004e6f74657300\n'
            b'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 pid=400 class=6e6f746573004e6f74657300\n', 1)
        self.validate(helper, images)
        unmanaged = notes().replace(b'N00_X11_CLIENTS 00000010,00000020\n',
                                    b'N00_X11_CLIENTS 00000010\n', 1)
        with self.assertRaisesRegex(ValueError, 'not managed'):
            self.validate(unmanaged, images)

    def test_notes_stacking_order_must_put_notes_above_home(self):
        images = frames()
        good = notes()
        self.validate(good, images)
        ime_class = '6d6565676f2d696d2d7569736572766572004d6565676f2d696d2d756973657276657200'
        for stage in CHINESE.STAGES:
            block = stage_block(stage)
            old = ('N00_X11_CLIENTS 00000020,00000010\n' if stage == 'returned'
                   else 'N00_X11_CLIENTS 00000010,00000020\n')
            new = ('N00_X11_CLIENTS 00000010,00000020\n' if stage == 'returned'
                   else 'N00_X11_CLIENTS 00000020,00000010\n')
            bad = good.replace(block.encode(), block.replace(old, new, 1).encode(), 1)
            with self.subTest(stage=stage):
                with self.assertRaisesRegex(ValueError, 'below'):
                    self.validate(bad, images)
        # The input method window may remain above Notes while typing.
        block = stage_block('layout_en')
        ime = block.replace('N00_X11_CLIENTS 00000010,00000020\n',
                            'N00_X11_CLIENTS 00000010,00000020,00000030\n', 1).replace(
            'N00_X11_INSPECT_OK\n',
            'N00_X11_WINDOW id=00000030 map=2 geometry=864x480+0+0 pid=363 class='
            + ime_class + '\nN00_X11_INSPECT_OK\n', 1)
        self.validate(good.replace(block.encode(), ime.encode(), 1), images)

    def test_keyboard_layout_candidate_and_pin_checks(self):
        images = frames()
        with self.assertRaises(ValueError):
            self.validate(notes(), {**images, 'layout_en': images['layout_zh']})
        with self.assertRaises(ValueError):
            self.validate(notes(), {**images, 'candidates': images['layout_zh']})
        with self.assertRaises(ValueError):
            self.validate(notes(), {**images, 'committed': images['candidates']})
        with self.assertRaises(ValueError):
            self.validate(notes(), images, pins={('layout_zh', 'keyboard_zh'): '0' * 64})
        with self.assertRaises(ValueError):
            self.validate(notes(), {stage: image for stage, image in images.items()
                                    if stage != 'returned'})

    def test_prepare_records_native_resource_manifest(self):
        payloads, metadata = CHINESE.prepare()
        self.assertIn('chinese-guest.sh', payloads)
        self.assertEqual(metadata['resource_sha256'], CHINESE.RESOURCES)
        self.assertEqual(len(metadata['resource_sha256']), 19)
        self.assertEqual(metadata['pinyin_text'], '你好')
        self.assertIn('zh_cn_pinyin.xml', metadata['layout_config'])


if __name__ == '__main__':
    unittest.main()
