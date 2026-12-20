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


def process(pid=400):
    return (f'Name:\tnotes\nState:\tS (sleeping)\nTgid:\t{pid}\nPid:\t{pid}\n'
            f'PPid:\t1\nTracerPid:\t0\nUid:\t29999\t29999\t29999\t29999\n')


def state(ime_pid=369, notes=True):
    gconf = '\n'.join(f'{key}={value}' for key, value in CHINESE.GCONF.items())
    resources = '\n'.join(f'N00_CHINESE_RESOURCE {path} {digest}'
                          for path, digest in sorted(CHINESE.RESOURCES.items()))
    envs = [f'N00_CHINESE_ENV {name} pid=100 LANG=zh_CN LC_ALL=zh_CN'
            for name in CHINESE.ENV_PROCESSES]
    if notes:
        envs.append('N00_CHINESE_ENV notes pid=400 LANG=zh_CN LC_ALL=zh_CN')
    return ('\nN00_CHINESE_STATE_BEGIN\n'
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
            f'N00_CHINESE_IME_PID {ime_pid}\nN00_CHINESE_SOGOU_MAPPED 1\n'
            'N00_CHINESE_ENGINE_END\nN00_CHINESE_STATE_END\n').encode()


def stage_block(stage, notes_pid=400):
    saved = stage in ('saved', 'returned')
    active = HOME['home_window'] if stage == 'returned' else '00000020'
    text = (f'\nN00_KEYBOARD_BEGIN_{stage}\nN00_NOTES_PID {notes_pid}\n' + process(notes_pid) +
            f'{KEYBOARD.NOTES_MD5}  /usr/bin/notes\n' +
            f'{KEYBOARD.NOTES_MD5}  /proc/{notes_pid}/exe\n' +
            'QT_IM_MODULE=MInputContext\nN00_NOTES_INPUT_CONTEXT_MAPPED\n' +
            f'N00_X11_ACTIVE id={active}\n')
    if stage != 'returned':
        text += (f'N00_X11_WINDOW id={active} map=2 geometry=864x480+0+0 pid={notes_pid} '
                 'class=6e6f746573004e6f74657300\n')
    if saved:
        text += f'N00_NOTES_TEXT_HEX {CHINESE.PINYIN_HEX}\n'
    text += (f'N00_NOTES_COUNT {int(saved)}\nN00_KEYBOARD_EXIT_{stage}_0\n'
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
        result = CHINESE.validate_state(state(), expected_ime_pid=369, require_notes=True)
        self.assertEqual(result['resources'], len(CHINESE.RESOURCES))
        self.assertEqual(result['gconf']['/meegotouch/i18n/language'], 'zh')
        self.assertEqual(result['gconf']['/meegotouch/inputmethods/onscreen/enabled'], CHINESE.LAYOUTS)
        self.assertTrue(result['sogou_mapped'])
        self.assertEqual(result['ime_pid'], 369)
        self.assertIn('MHei18030C5.ttf', result['font'])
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
                    CHINESE.validate_state(state().replace(old.encode(), new.encode()))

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
                CHINESE.validate_state(bad)

    def test_locale_environment_and_font_are_required(self):
        for old, new in ((b'LC_ALL=zh_CN\nLC_CTYPE', b'LC_ALL=C\nLC_CTYPE'),
                         (b'C zh_CN zh_CN.utf8', b'C en_US en_US.utf8'),
                         (b'LANG=zh_CN\nLC_ALL=zh_CN\nLC_CTYPE', b'LANG=C\nLC_ALL=C\nLC_CTYPE'),
                         (b'N00_CHINESE_ENV mcompositor pid=100 LANG=zh_CN LC_ALL=zh_CN',
                          b'N00_CHINESE_ENV mcompositor pid=100 LANG=C LC_ALL=C')):
            with self.subTest(new=new):
                text = state().replace(old, new, 1)
                with self.assertRaises(ValueError):
                    CHINESE.validate_state(text)
        font = state().replace(b'MHei18030C5|/usr/share/fonts/nokia/MHei18030C5.ttf',
                               b'DejaVu Sans|/usr/share/fonts/dejavu/DejaVuSans.ttf')
        with self.assertRaises(ValueError):
            CHINESE.validate_state(font)

    def test_sogou_mapping_must_belong_to_the_original_ime(self):
        self.assertEqual(CHINESE.validate_state(state(), expected_ime_pid=369)['ime_pid'], 369)
        for bad in (state().replace(b'N00_CHINESE_SOGOU_MAPPED 1', b'N00_CHINESE_SOGOU_MAPPED 0'),
                    state(ime_pid=370),
                    state().replace(b'N00_CHINESE_IME_PID 369', b'N00_CHINESE_IME_PID absent')):
            with self.assertRaises(ValueError):
                CHINESE.validate_state(bad, expected_ime_pid=369)
        with self.assertRaises(ValueError):
            CHINESE.validate_state(state(notes=False), expected_ime_pid=369, require_notes=True)

    def test_state_block_must_be_unique(self):
        with self.assertRaises(ValueError):
            CHINESE.validate_state(state() + state())
        with self.assertRaises(ValueError):
            CHINESE.validate_state(b'no Chinese state here')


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
