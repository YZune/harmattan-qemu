"""Host-only regressions for the PR #43 review findings.

The fixtures are synthetic serial evidence and temporary directories only.
No guest, QEMU, real user profile or personal database is opened or modified.
The shell harness executes the actual ``keyboard-inspect`` branch and
``inspect_keyboard_notes`` function source with stubbed guest commands.
"""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import test_arm64_launcher as T


SCRIPTS = Path(__file__).resolve().parents[1]
SHELL = T.load('review_shell', 'diagnose-arm64-shell.py')
LAUNCHER = T.LAUNCHER
KEYBOARD = T.KEYBOARD


def snapshot_tree(path):
    """Return contents, modes and mtimes for a directory tree."""
    result = {}
    for item in sorted(path.rglob('*')):
        stat = item.stat()
        result[str(item.relative_to(path))] = (
            item.is_dir(),
            item.read_bytes() if item.is_file() else None,
            stat.st_mode,
            stat.st_mtime_ns,
        )
    return result


def sanitized_environment(**overrides):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith('HARMATTAN_')}
    env.update({key: str(value) for key, value in overrides.items()})
    return env


class PersistentProfileGuardTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='n00-launcher-profile-guard-'))
        self.addCleanup(shutil.rmtree, self.root)
        self.profile = self.root / 'profile'
        self.profile.mkdir()
        (self.profile / 'valuable-file').write_bytes(b'keep me\n')
        self.workspace = self.root / 'workspace'
        self.workspace.mkdir()
        self.base = self.root / 'base.raw'
        self.base.write_bytes(b'base')
        self.out = self.root / 'output'

    def test_shell_rejects_original_profile_with_lockscreen_off_and_leaves_profile_untouched(self):
        env = sanitized_environment(
            HARMATTAN_UI_LAUNCHER='original',
            HARMATTAN_USER_PROFILE=self.profile,
            HARMATTAN_UI_LOCKSCREEN='off',
            HARMATTAN_PORT_WORKSPACE=self.workspace,
        )
        before = snapshot_tree(self.profile)
        result = subprocess.run(['sh', str(SCRIPTS / 'run-arm64-ui.sh')], env=env,
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(b'disposable snapshot', result.stderr)
        self.assertEqual(snapshot_tree(self.profile), before)
        # The guard runs before the run directory or any disk clone exists.
        self.assertEqual(list(self.workspace.iterdir()), [])

    def test_shell_profile_guard_does_not_reject_the_direct_launcher(self):
        env = sanitized_environment(
            HARMATTAN_UI_LAUNCHER='direct',
            HARMATTAN_USER_PROFILE=self.profile,
            HARMATTAN_UI_LOCKSCREEN='off',
            HARMATTAN_PORT_WORKSPACE=self.workspace,
        )
        before = snapshot_tree(self.profile)
        result = subprocess.run(['sh', str(SCRIPTS / 'run-arm64-ui.sh')], env=env,
                                capture_output=True, timeout=10)
        # Without build files the direct path fails later (exit 1), not at the
        # original-launcher profile guard.
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn(b'disposable snapshot', result.stderr)
        self.assertEqual(snapshot_tree(self.profile), before)
        self.assertEqual(list(self.workspace.iterdir()), [])

    def test_controller_rejects_original_profile_before_opening_output_or_profile(self):
        argv = ['diagnose-arm64-shell.py', '--output', str(self.out),
                '--profile', str(self.profile), '--profile-base', str(self.base),
                '--profile-image-tool', str(self.root / 'qemu-img'),
                '--interactive', '--launcher', 'original', '--',
                'qemu-system-arm', '-snapshot']
        before = snapshot_tree(self.profile)
        stderr = io.StringIO()
        with mock.patch.object(sys, 'argv', argv), contextlib.redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as raised:
                SHELL.main()
        self.assertEqual(raised.exception.code, 2)
        self.assertIn('disposable snapshot', stderr.getvalue())
        self.assertEqual(snapshot_tree(self.profile), before)
        self.assertFalse(self.out.exists())


class X11InspectionFailureTests(unittest.TestCase):
    """Run the real guest shell inspection code with stubbed guest commands."""

    def run_keyboard_inspect(self, mode):
        root = Path(tempfile.mkdtemp(prefix='n00-x11-inspect-'))
        self.addCleanup(shutil.rmtree, root)
        (root / 'status').write_text(
            'Name:\tnotes\nState:\tS (sleeping)\nTgid:\t492\nPid:\t492\nPPid:\t489\nTracerPid:\t0\n')
        (root / 'environ').write_text('QT_IM_MODULE=MInputContext\0X=1\n')
        (root / 'maps').write_text(
            '1000-2000 r-xp 00000000 00:00 0 '
            '/usr/lib/qt4/plugins/inputmethods/libminputcontext.so\n')
        trace = root / 'trace'
        trace.write_text('')

        ime_source = (SCRIPTS / 'input-method-guest.sh').read_text()
        inspect = re.search(r'^inspect_keyboard_notes\(\) \{\n.*?^\}\n', ime_source,
                            re.M | re.S).group()
        guest_source = (SCRIPTS / 'diagnose-shell-guest.sh').read_text()
        branch = re.search(r'^    keyboard-inspect\)\n.*?^        ;;\n', guest_source,
                           re.M | re.S).group()
        inspect = inspect.replace('"/proc/$notes_pid/status"', shlex.quote(str(root / 'status')))
        inspect = inspect.replace('"/proc/$notes_pid/environ"', shlex.quote(str(root / 'environ')))
        inspect = inspect.replace('"/proc/$notes_pid/maps"', shlex.quote(str(root / 'maps')))
        inspect = inspect.replace('perl /tmp/n00-shell-x11.pl', 'x11_inspect')
        inspect = inspect.replace('/tmp/n00-ui-helpers/keyboard-notes-read', 'notes_read')
        prelude = r'''set -eu
pidof() { printf '492\n'; }
md5sum() {
    printf '59a2e909cacfdcedf2423a85913724bd  /usr/bin/notes\n'
    printf '59a2e909cacfdcedf2423a85913724bd  /proc/492/exe\n'
}
report_input_method() { printf 'N00_IME_BEGIN\nN00_IME_END\n'; }
report_launcher_state() { printf 'N00_LAUNCHER_STATE_BEGIN\nN00_LAUNCHER_STATE_END\n'; }
x11_inspect() {
    printf 'N00_X11_WM check=00600017 self=00600017\n'
    printf 'N00_X11_ACTIVE id=01000002\n'
    printf 'N00_X11_CLIENTS 01200002,01000002\n'
    printf 'N00_X11_WINDOW id=01000002 map=2 geometry=864x480+0+0 pid=492 class=notes\n'
    if [ "$X11_MODE" = partial ]; then exit 17; fi
    printf 'N00_X11_INSPECT_OK\n'
    if [ "$X11_MODE" = reported17 ]; then exit 17; fi
}
notes_read() {
    printf 'notesread\n' >> "$TRACE"
    printf 'N00_NOTES_TEXT_HEX 51656D75\nN00_NOTES_COUNT 1\n'
}
'''
        script = prelude + inspect + '\ncase "$1" in\n' + branch + 'esac\n'
        (root / 'script.sh').write_text(script)
        env = {'PATH': '/usr/bin:/bin', 'TRACE': str(trace), 'X11_MODE': mode,
               'N00_UI_LAUNCHER': 'original'}
        result = subprocess.run(['sh', str(root / 'script.sh'), 'keyboard-inspect'],
                                env=env, capture_output=True, timeout=5)
        return result, trace.read_text()

    def test_partial_x11_report_propagates_17_and_the_database_read_cannot_mask_it(self):
        for mode in ('partial', 'reported17'):
            with self.subTest(mode=mode):
                result, trace = self.run_keyboard_inspect(mode)
                self.assertEqual(result.returncode, 17, result.stderr)
                # The database helper would succeed if it ran; the X11 error
                # stops the command before it and before launcher state.
                self.assertEqual(trace, '')
                self.assertNotIn(b'N00_NOTES_TEXT_HEX', result.stdout)
                self.assertNotIn(b'N00_LAUNCHER_STATE_BEGIN', result.stdout)
                if mode == 'partial':
                    self.assertNotIn(b'N00_X11_INSPECT_OK', result.stdout)
                else:
                    # Even a report that printed the marker cannot mask exit 17.
                    self.assertEqual(result.stdout.count(b'N00_X11_INSPECT_OK'), 1)

    def test_successful_inspection_reaches_the_database_read_and_launcher_state(self):
        result, trace = self.run_keyboard_inspect('ok')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count(b'N00_X11_INSPECT_OK'), 1)
        self.assertIn(b'N00_NOTES_TEXT_HEX 51656D75', result.stdout)
        self.assertEqual(result.stdout.count(b'N00_LAUNCHER_STATE_BEGIN'), 1)
        self.assertEqual(trace, 'notesread\n')


class NotesKeyboardMarkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = T.keyboard_frames()
        cls.layout = {
            stage: hashlib.sha256(
                KEYBOARD.portrait_crop(cls.frames[stage], (0, 550, 480, 864))).hexdigest()
            for stage in KEYBOARD.LAYOUT_RGB}

    def validate(self, data, **kwargs):
        with mock.patch.object(KEYBOARD, 'LAYOUT_RGB', self.layout):
            return KEYBOARD.validate_notes(data, T.NOTES_HOME, self.frames, **kwargs)

    def test_x11_completion_marker_is_required_exactly_once_in_each_stage(self):
        self.validate(T.keyboard_serial(launcher_mode='direct'))
        partial = T.keyboard_serial(launcher_mode='direct').replace(b'N00_X11_INSPECT_OK\n', b'', 1)
        duplicate = T.keyboard_serial(launcher_mode='direct').replace(
            b'N00_X11_INSPECT_OK\n', b'N00_X11_INSPECT_OK\nN00_X11_INSPECT_OK\n', 1)
        # The database text is untouched in both faults, so only the X11
        # completion marker can reject the report.
        self.assertIn(b'N00_NOTES_TEXT_HEX 51656D75', partial)
        for bad in (partial, duplicate):
            with self.subTest(bad=bad[:60]):
                with self.assertRaisesRegex(ValueError, 'X11 inspection incomplete'):
                    self.validate(bad)

    def test_mapped_notes_windows_are_counted_before_geometry_and_must_be_managed(self):
        serial = T.keyboard_serial(launcher_mode='direct')
        duplicate = T.mutate_between(
            serial, *T.keyboard_segment('editor'),
            b'N00_X11_CLIENTS 00000010,00000020\n',
            b'N00_X11_CLIENTS 00000010,00000020,00000030\n')
        duplicate = T.mutate_between(
            duplicate, *T.keyboard_segment('editor'),
            b'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 pid=600 class=6e6f746573004e6f74657300\n',
            b'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 pid=600 class=6e6f746573004e6f74657300\n'
            b'N00_X11_WINDOW id=00000030 map=2 geometry=854x480+0+0 pid=600 class=6e6f746573004e6f74657300\n')
        with self.assertRaisesRegex(ValueError, 'duplicate Notes window'):
            self.validate(duplicate)
        # An unmapped helper window is not part of the count.
        helper = T.mutate_between(
            serial, *T.keyboard_segment('editor'),
            b'N00_X11_INSPECT_OK\n',
            b'N00_X11_WINDOW id=00000030 map=0 geometry=432x192+0+0 pid=600 '
            b'class=6e6f746573004e6f74657300\nN00_X11_INSPECT_OK\n')
        self.validate(helper)
        unmanaged = T.mutate_between(
            serial, *T.keyboard_segment('editor'),
            b'N00_X11_CLIENTS 00000010,00000020\n',
            b'N00_X11_CLIENTS 00000010\n')
        with self.assertRaisesRegex(ValueError, 'not managed'):
            self.validate(unmanaged)


class MappedResumeWindowTests(unittest.TestCase):
    def run_resume(self, **kwargs):
        return KEYBOARD.validate_resume(
            T.keyboard_serial() + T.keyboard_resume_stage(**kwargs), T.NOTES_HOME,
            T.APP_PID, '00000020', launcher_mode='original', launcher_pid=T.DAEMON_PID)

    def test_different_size_or_position_duplicate_mapped_notes_window_is_rejected(self):
        self.assertEqual(self.run_resume()['duplicate_windows'], 0)
        for geometry in ('854x480+0+0', '864x480+8+0', '480x864+0+0'):
            with self.subTest(geometry=geometry):
                with self.assertRaisesRegex(ValueError, 'duplicate Notes window'):
                    self.run_resume(mapped=[('00000020', 2), ('00000030', 2, geometry)])
        # A second mapped Notes window that is not in the client list is not
        # silently ignored either.
        with self.assertRaisesRegex(ValueError, 'not managed'):
            self.run_resume(mapped=[('00000020', 2)], clients='00000010')

    def test_unmapped_helper_windows_are_not_counted_but_single_window_geometry_is_verified(self):
        helper = self.run_resume(mapped=[('00000020', 2), ('00000030', 0, '432x192+0+0')])
        self.assertEqual(helper['window'], '00000020')
        with self.assertRaisesRegex(ValueError, 'geometry'):
            self.run_resume(mapped=[('00000020', 2, '854x480+0+0')])

    def test_resume_x11_completion_marker_is_required_exactly_once(self):
        good = T.keyboard_serial() + T.keyboard_resume_stage()
        for bad in (good.replace(b'N00_X11_INSPECT_OK\nN00_RESUME_EXIT_0', b'N00_RESUME_EXIT_0'),
                    good.replace(b'N00_X11_INSPECT_OK\nN00_RESUME_EXIT_0',
                                 b'N00_X11_INSPECT_OK\nN00_X11_INSPECT_OK\nN00_RESUME_EXIT_0')):
            with self.subTest(bad=bad[-120:]):
                with self.assertRaisesRegex(ValueError, 'X11 inspection incomplete'):
                    KEYBOARD.validate_resume(bad, T.NOTES_HOME, T.APP_PID, '00000020',
                                             launcher_mode='original', launcher_pid=T.DAEMON_PID)


class ReactivationHistoryTests(unittest.TestCase):
    """The cumulative audit log must append one fresh invoker activation."""

    @staticmethod
    def before_and_after(app):
        if app == 'calc':
            before_state = T.calc_state(app_pid=T.APP_PID,
                                        compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID)])
            after_state = T.calc_state(
                app_pid=T.APP_PID,
                compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                        T.invoker_event(T.REOPEN_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
            before = LAUNCHER.validate_state(before_state, app='calc', app_pid=T.APP_PID)
            after = LAUNCHER.validate_state(after_state, app='calc', app_pid=T.APP_PID)
            fresh = T.REOPEN_INVOKER_PID
        else:
            before = LAUNCHER.validate_state(
                T.notes_state(app_pid=T.APP_PID), app='notes', app_pid=T.APP_PID)
            after_state = T.notes_state(
                app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID, T.RESUME_INVOKER_PID],
                compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                        T.invoker_event(T.RESUME_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
            after = LAUNCHER.validate_state(after_state, app='notes', app_pid=T.APP_PID)
            fresh = T.RESUME_INVOKER_PID
        return before, after, fresh

    def test_a_fresh_activation_is_accepted_for_both_apps(self):
        for app in ('calc', 'notes'):
            with self.subTest(app=app):
                before, after, fresh = self.before_and_after(app)
                result = LAUNCHER.validate_reactivation(before, after, app, app_pid=T.APP_PID)
                self.assertEqual(result['invoker_pid'], fresh)
                self.assertEqual(result['previous_invoker_events'], 1)

    def test_missing_repeated_stale_and_invalid_activation_events_are_rejected(self):
        for app in ('calc', 'notes'):
            before, after, fresh = self.before_and_after(app)
            with self.subTest(app=app, case='missing'):
                same = {**after, 'invoker_events': list(before['invoker_events']),
                        'compat_events': before['compat_events']}
                with self.assertRaisesRegex(ValueError, 'exactly one new invoker'):
                    LAUNCHER.validate_reactivation(before, same, app, app_pid=T.APP_PID)
            with self.subTest(app=app, case='repeated-earlier-pid'):
                repeated = list(after['invoker_events']) + [{
                    'pid': T.INVOKER_PID, 'live': True, 'exe_md5': None}]
                bad = {**after, 'invoker_events': repeated,
                       'compat_events': after['compat_events'] + 1}
                with self.assertRaises(ValueError):
                    LAUNCHER.validate_reactivation(before, bad, app, app_pid=T.APP_PID)
            with self.subTest(app=app, case='duplicate-new-event'):
                duplicate = list(after['invoker_events']) + [after['invoker_events'][-1]]
                bad = {**after, 'invoker_events': duplicate,
                       'compat_events': after['compat_events'] + 1}
                with self.assertRaises(ValueError):
                    LAUNCHER.validate_reactivation(before, bad, app, app_pid=T.APP_PID)
            with self.subTest(app=app, case='stale-history'):
                stale = {**after, 'invoker_events': [after['invoker_events'][-1]]
                         + before['invoker_events']}
                with self.assertRaisesRegex(ValueError, 'stale or reordered'):
                    LAUNCHER.validate_reactivation(before, stale, app, app_pid=T.APP_PID)
            for invalid in (0, -1, None, True):
                with self.subTest(app=app, invalid=invalid):
                    bad = {**after, 'invoker_events': before['invoker_events'] + [{
                        'pid': invalid, 'live': False, 'exe_md5': LAUNCHER.INVOKER_MD5}]}
                    with self.assertRaisesRegex(ValueError, 'positive PID'):
                        LAUNCHER.validate_reactivation(before, bad, app, app_pid=T.APP_PID)
            with self.subTest(app=app, case='pid-collides-with-app'):
                collide = {**after, 'invoker_events': before['invoker_events'] + [{
                    'pid': T.APP_PID, 'live': False, 'exe_md5': LAUNCHER.INVOKER_MD5}]}
                with self.assertRaisesRegex(ValueError, 'collides'):
                    LAUNCHER.validate_reactivation(before, collide, app, app_pid=T.APP_PID)
            with self.subTest(app=app, case='new-application-grant'):
                extra_grant = {**after, 'compat_events': after['compat_events'] + 1}
                with self.assertRaisesRegex(ValueError, 'unexpected launcher audit events'):
                    LAUNCHER.validate_reactivation(before, extra_grant, app, app_pid=T.APP_PID)
            with self.subTest(app=app, case='new-application-process'):
                extra_app = {**after, 'applications': {app: T.APP_PID, 'other': 777}}
                with self.assertRaisesRegex(ValueError, 'different application|second instance'):
                    LAUNCHER.validate_reactivation(before, extra_app, app, app_pid=T.APP_PID)

    def test_notes_serial_must_show_a_new_invoker_event_after_retap(self):
        serial = T.keyboard_serial()
        good = KEYBOARD.validate_resume(serial + T.keyboard_resume_stage(), T.NOTES_HOME,
                                        T.APP_PID, '00000020',
                                        launcher_mode='original', launcher_pid=T.DAEMON_PID)
        self.assertEqual(good['activation']['invoker_pid'], T.RESUME_INVOKER_PID)
        # Missing event: the re-tap history still has only the cold launch event.
        missing = T.keyboard_resume_stage(state=T.notes_state(app_pid=T.APP_PID))
        with self.assertRaisesRegex(ValueError, 'exactly one new invoker'):
            KEYBOARD.validate_resume(serial + missing, T.NOTES_HOME, T.APP_PID, '00000020',
                                     launcher_mode='original', launcher_pid=T.DAEMON_PID)
        # Repeated event: the cold invoker PID is appended again.
        repeated_state = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID],
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(T.INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaises(ValueError):
            KEYBOARD.validate_resume(serial + T.keyboard_resume_stage(state=repeated_state),
                                     T.NOTES_HOME, T.APP_PID, '00000020',
                                     launcher_mode='original', launcher_pid=T.DAEMON_PID)
        # Stale history: the cold launch event is gone.
        stale_state = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=[T.RESUME_INVOKER_PID],
            compat=[T.invoker_event(T.RESUME_INVOKER_PID),
                    T.app_event('notes', T.APP_PID)])
        with self.assertRaisesRegex(ValueError, 'stale or reordered'):
            KEYBOARD.validate_resume(serial + T.keyboard_resume_stage(state=stale_state),
                                     T.NOTES_HOME, T.APP_PID, '00000020',
                                     launcher_mode='original', launcher_pid=T.DAEMON_PID)
        # Invalid PID: zero / negative activation PID with a pinned digest.
        for value in (0, -1):
            with self.subTest(value=value):
                invalid_state = T.notes_state(
                    app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID],
                    compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                            f'N00_LAUNCHER_COMPAT event=invoker value={value} '
                            f'exe_md5={LAUNCHER.INVOKER_MD5}'])
                with self.assertRaisesRegex(ValueError, 'not positive'):
                    KEYBOARD.validate_resume(serial + T.keyboard_resume_stage(state=invalid_state),
                                             T.NOTES_HOME, T.APP_PID, '00000020',
                                             launcher_mode='original', launcher_pid=T.DAEMON_PID)
        # A new application grant (same app PID repeated) is rejected too.
        extra_grant_state = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID, T.RESUME_INVOKER_PID],
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(T.RESUME_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5),
                    T.app_event('notes', T.APP_PID)])
        with self.assertRaisesRegex(ValueError, 'unexpected launcher audit events'):
            KEYBOARD.validate_resume(serial + T.keyboard_resume_stage(state=extra_grant_state),
                                     T.NOTES_HOME, T.APP_PID, '00000020',
                                     launcher_mode='original', launcher_pid=T.DAEMON_PID)

    def test_calculator_serial_must_show_a_new_invoker_event_after_reopen(self):
        good = T.CALC.validate_serial(T.calc_serial(), T.CALC_HOME,
                                      launcher_mode='original', launcher_pid=T.DAEMON_PID)
        self.assertEqual(good['reactivation']['invoker_pid'], T.REOPEN_INVOKER_PID)
        old_state = T.calc_state(app_pid=T.APP_PID)
        missing = T.calc_serial(states={'reopened': {'state': old_state},
                                        'final': {'state': old_state}})
        with self.assertRaisesRegex(ValueError, 'exactly one new invoker'):
            T.CALC.validate_serial(missing, T.CALC_HOME, launcher_mode='original',
                                   launcher_pid=T.DAEMON_PID)
        repeated_state = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                    T.invoker_event(T.INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
        repeated = T.calc_serial(states={'reopened': {'state': repeated_state},
                                         'final': {'state': repeated_state}})
        with self.assertRaises(ValueError):
            T.CALC.validate_serial(repeated, T.CALC_HOME, launcher_mode='original',
                                   launcher_pid=T.DAEMON_PID)
        stale_state = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.REOPEN_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5),
                    T.app_event('calc', T.APP_PID)])
        stale = T.calc_serial(states={'reopened': {'state': stale_state},
                                      'final': {'state': stale_state}})
        with self.assertRaisesRegex(ValueError, 'stale or reordered'):
            T.CALC.validate_serial(stale, T.CALC_HOME, launcher_mode='original',
                                   launcher_pid=T.DAEMON_PID)
        for value in (0, -1):
            with self.subTest(value=value):
                invalid_state = T.calc_state(
                    app_pid=T.APP_PID,
                    compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                            f'N00_LAUNCHER_COMPAT event=invoker value={value} '
                            f'exe_md5={LAUNCHER.INVOKER_MD5}'])
                with self.assertRaisesRegex(ValueError, 'not positive'):
                    T.CALC.validate_serial(
                        T.calc_serial(states={'reopened': {'state': invalid_state},
                                              'final': {'state': invalid_state}}),
                        T.CALC_HOME, launcher_mode='original', launcher_pid=T.DAEMON_PID)
        extra_grant_state = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                    T.invoker_event(T.REOPEN_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5),
                    T.app_event('calc', T.APP_PID)])
        with self.assertRaisesRegex(ValueError, 'unexpected launcher audit events'):
            T.CALC.validate_serial(
                T.calc_serial(states={'reopened': {'state': extra_grant_state},
                                      'final': {'state': extra_grant_state}}),
                T.CALC_HOME, launcher_mode='original', launcher_pid=T.DAEMON_PID)
        # An extra activation after the final return to Home also fails.
        extra_final = T.calc_serial(states={'final': {'state': T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                    T.invoker_event(T.REOPEN_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5),
                    T.invoker_event(777, md5=LAUNCHER.INVOKER_MD5)])}})
        with self.assertRaisesRegex(ValueError, 'unexpected invoker activation after the final'):
            T.CALC.validate_serial(extra_final, T.CALC_HOME, launcher_mode='original',
                                   launcher_pid=T.DAEMON_PID)


if __name__ == '__main__':
    unittest.main()
