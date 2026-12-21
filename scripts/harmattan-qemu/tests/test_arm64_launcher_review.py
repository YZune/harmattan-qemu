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

    def test_original_mode_audit_history_and_negative_offset_window_duplicates(self):
        serial = T.keyboard_serial()
        app_line = T.app_event('notes', T.APP_PID).encode() + b'\n'
        duplicate_grant = serial.replace(app_line, app_line * 2)
        with self.assertRaisesRegex(ValueError, 'exactly one adapter app grant'):
            self.validate(duplicate_grant, launcher_mode='original',
                          launcher_pid=T.DAEMON_PID)
        early_state = T.notes_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(T.RESUME_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaisesRegex(ValueError, 'unexpected launcher audit event before the re-tap'):
            self.validate(T.keyboard_serial(states={'saved': {'state': early_state}}),
                          launcher_mode='original', launcher_pid=T.DAEMON_PID)
        no_invoker = T.notes_state(app_pid=T.APP_PID,
                                   compat=[T.app_event('notes', T.APP_PID)])
        with self.assertRaisesRegex(ValueError, 'no verified invoker credential request'):
            self.validate(T.keyboard_serial(states={'returned': {'state': no_invoker}}),
                          launcher_mode='original', launcher_pid=T.DAEMON_PID)
        for geometry in ('864x480+-8+0', '864x480+0+-8', '854x480+0+0'):
            with self.subTest(geometry=geometry):
                duplicate = T.mutate_between(
                    serial, *T.keyboard_segment('editor'),
                    b'N00_X11_CLIENTS 00000010,00000020\n',
                    b'N00_X11_CLIENTS 00000010,00000020,00000030\n')
                duplicate = T.mutate_between(
                    duplicate, *T.keyboard_segment('editor'),
                    b'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 pid=600 '
                    b'class=6e6f746573004e6f74657300\n',
                    b'N00_X11_WINDOW id=00000020 map=2 geometry=864x480+0+0 pid=600 '
                    b'class=6e6f746573004e6f74657300\n' +
                    f'N00_X11_WINDOW id=00000030 map=2 geometry={geometry} pid=600 '
                    'class=6e6f746573004e6f74657300\n'.encode())
                with self.assertRaisesRegex(ValueError, 'duplicate Notes window'):
                    self.validate(duplicate, launcher_mode='original',
                                  launcher_pid=T.DAEMON_PID)


    def test_notes_stacking_order_must_put_notes_above_home(self):
        ime_class = b'meego-im-uiserver\0Meego-im-uiserver\0'.hex().encode()
        for mode, kwargs in (('direct', {}),
                             ('original', {'launcher_pid': T.DAEMON_PID})):
            serial = T.keyboard_serial(launcher_mode=mode)
            self.validate(serial, launcher_mode=mode, **kwargs)
            for stage in KEYBOARD.STAGES:
                good_clients = (b'N00_X11_CLIENTS 00000020,00000010\n'
                                if stage == 'returned'
                                else b'N00_X11_CLIENTS 00000010,00000020\n')
                bad_clients = (b'N00_X11_CLIENTS 00000010,00000020\n'
                               if stage == 'returned'
                               else b'N00_X11_CLIENTS 00000020,00000010\n')
                # Keep N00_X11_ACTIVE unchanged; swap only the managed
                # stacking order of Home and Notes.
                bad = T.mutate_between(serial, *T.keyboard_segment(stage),
                                       good_clients, bad_clients)
                with self.subTest(mode=mode, stage=stage):
                    with self.assertRaisesRegex(ValueError, 'below'):
                        self.validate(bad, launcher_mode=mode, **kwargs)
            # The input method window may remain above Notes while typing.
            ime = T.mutate_between(
                serial, *T.keyboard_segment('editor'),
                b'N00_X11_CLIENTS 00000010,00000020\n',
                b'N00_X11_CLIENTS 00000010,00000020,00000030\n')
            ime = T.mutate_between(
                ime, *T.keyboard_segment('editor'), b'N00_X11_INSPECT_OK\n',
                b'N00_X11_WINDOW id=00000030 map=2 geometry=864x480+0+0 pid=363 class='
                + ime_class + b'\nN00_X11_INSPECT_OK\n')
            self.validate(ime, launcher_mode=mode, **kwargs)


class MappedResumeWindowTests(unittest.TestCase):
    def run_resume(self, **kwargs):
        return KEYBOARD.validate_resume(
            T.keyboard_serial() + T.keyboard_resume_stage(**kwargs), T.NOTES_HOME,
            T.APP_PID, '00000020', launcher_mode='original', launcher_pid=T.DAEMON_PID)

    def test_different_size_or_position_duplicate_mapped_notes_window_is_rejected(self):
        self.assertEqual(self.run_resume()['duplicate_windows'], 0)
        for geometry in ('854x480+0+0', '864x480+8+0', '480x864+0+0',
                         '864x480+-8+0', '864x480+0+-8', '854x480+-8+0'):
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
        negative_helper = self.run_resume(
            mapped=[('00000020', 2), ('00000030', 0, '432x192+-8+0')])
        self.assertEqual(negative_helper['window'], '00000020')
        for geometry in ('854x480+0+0', '864x480+-8+0', '864x480+0+-8'):
            with self.subTest(single_geometry=geometry):
                with self.assertRaisesRegex(ValueError, 'geometry'):
                    self.run_resume(mapped=[('00000020', 2, geometry)])

    def test_resume_x11_completion_marker_is_required_exactly_once(self):
        good = T.keyboard_serial() + T.keyboard_resume_stage()
        for bad in (good.replace(b'N00_X11_INSPECT_OK\nN00_RESUME_EXIT_0', b'N00_RESUME_EXIT_0'),
                    good.replace(b'N00_X11_INSPECT_OK\nN00_RESUME_EXIT_0',
                                 b'N00_X11_INSPECT_OK\nN00_X11_INSPECT_OK\nN00_RESUME_EXIT_0')):
            with self.subTest(bad=bad[-120:]):
                with self.assertRaisesRegex(ValueError, 'X11 inspection incomplete'):
                    KEYBOARD.validate_resume(bad, T.NOTES_HOME, T.APP_PID, '00000020',
                                             launcher_mode='original', launcher_pid=T.DAEMON_PID)


    def test_resume_stacking_order_must_put_notes_above_home(self):
        self.assertEqual(self.run_resume()['window'], '00000020')
        # Keep the active XID on Notes and swap only the managed stacking order.
        with self.assertRaisesRegex(ValueError, 'Notes window is below Home'):
            self.run_resume(clients='00000020,00000010')
        # A managed input-method window above Notes is legitimate.  Add the
        # IME window row and client entry to the resume observation.
        ime_class = b'meego-im-uiserver\0Meego-im-uiserver\0'.hex().encode()
        serial = T.keyboard_serial() + T.keyboard_resume_stage()
        serial = T.mutate_between(
            serial, b'N00_RESUME_BEGIN', b'N00_RESUME_DONE',
            b'N00_X11_CLIENTS 00000010,00000020\n',
            b'N00_X11_CLIENTS 00000010,00000020,00000030\n')
        serial = T.mutate_between(
            serial, b'N00_RESUME_BEGIN', b'N00_RESUME_DONE', b'N00_X11_INSPECT_OK\n',
            b'N00_X11_WINDOW id=00000030 map=2 geometry=864x480+0+0 pid=363 class='
            + ime_class + b'\nN00_X11_INSPECT_OK\n')
        result = KEYBOARD.validate_resume(serial, T.NOTES_HOME, T.APP_PID, '00000020',
                                          launcher_mode='original', launcher_pid=T.DAEMON_PID)
        self.assertEqual(result['window'], '00000020')
        # Direct-mode resume shares the same stacking rule.
        direct = T.keyboard_serial(launcher_mode='direct') + T.keyboard_resume_stage(
            launcher_mode='direct', clients='00000010,00000020')
        self.assertEqual(KEYBOARD.validate_resume(
            direct, T.NOTES_HOME, T.APP_PID, '00000020',
            launcher_mode='direct')['window'], '00000020')
        reversed_direct = T.keyboard_serial(launcher_mode='direct') + T.keyboard_resume_stage(
            launcher_mode='direct', clients='00000020,00000010')
        with self.assertRaisesRegex(ValueError, 'Notes window is below Home'):
            KEYBOARD.validate_resume(reversed_direct, T.NOTES_HOME, T.APP_PID, '00000020',
                                     launcher_mode='direct')


class ReactivationHistoryTests(unittest.TestCase):
    """Immutable cross-observation comparison of invoker activation history."""

    @staticmethod
    def fresh_pid(app):
        return T.REOPEN_INVOKER_PID if app == 'calc' else T.RESUME_INVOKER_PID

    def summary(self, app, *, invoker_pids, extra=(), cold_digest=True):
        cold = (T.invoker_event(T.INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)
                if cold_digest else T.invoker_event(T.INVOKER_PID))
        if app == 'calc':
            state = T.calc_state(
                app_pid=T.APP_PID, invoker_pids=invoker_pids,
                compat=[cold, T.app_event('calc', T.APP_PID), *extra])
            return LAUNCHER.validate_state(state, app='calc', app_pid=T.APP_PID,
                                           home_pid=T.HOME_PID)
        state = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=invoker_pids,
            compat=[cold, T.app_event('notes', T.APP_PID), *extra])
        return LAUNCHER.validate_state(state, app='notes', app_pid=T.APP_PID,
                                       home_pid=T.HOME_PID)

    def test_live_to_exited_invoker_passes_for_both_apps(self):
        for app in ('calc', 'notes'):
            with self.subTest(app=app):
                fresh = self.fresh_pid(app)
                stage = 'reopened' if app == 'calc' else 'resume'
                cold = self.summary(app, invoker_pids=[T.INVOKER_PID])
                live = self.summary(app, invoker_pids=[T.INVOKER_PID, fresh],
                                    extra=[T.invoker_event(fresh, md5=LAUNCHER.INVOKER_MD5)])
                exited = self.summary(app, invoker_pids=[T.INVOKER_PID],
                                      extra=[T.invoker_event(fresh, md5=LAUNCHER.INVOKER_MD5)])
                self.assertTrue(live['invoker_events'][-1]['live'])
                self.assertFalse(exited['invoker_events'][-1]['live'])
                activation = LAUNCHER.validate_audit_history(
                    [('returned', cold), (stage, live), ('final', exited)],
                    app, app_pid=T.APP_PID, reactivation=stage)
                self.assertEqual(activation['invoker_pid'], fresh)
                self.assertTrue(activation['live'])
                # The direct helper also ignores the live sample: the cold
                # invoker is live at returned and exited (digest retained) at
                # the re-tap while the fresh activation is live.
                cold_dead = self.summary(
                    app, invoker_pids=[fresh],
                    extra=[T.invoker_event(fresh, md5=LAUNCHER.INVOKER_MD5)])
                result = LAUNCHER.validate_reactivation(cold, cold_dead, app, app_pid=T.APP_PID)
                self.assertEqual(result['invoker_pid'], fresh)
                self.assertTrue(result['live'])

    def test_added_or_tampered_audit_events_are_rejected(self):
        for app in ('calc', 'notes'):
            fresh = self.fresh_pid(app)
            cold = self.summary(app, invoker_pids=[T.INVOKER_PID])
            with self.subTest(app=app, case='missing'):
                with self.assertRaisesRegex(ValueError, 'exactly one new invoker'):
                    LAUNCHER.validate_reactivation(cold, cold, app, app_pid=T.APP_PID)
            with self.subTest(app=app, case='extra-event'):
                extra = self.summary(
                    app, invoker_pids=[T.INVOKER_PID, fresh],
                    extra=[T.invoker_event(fresh, md5=LAUNCHER.INVOKER_MD5),
                           T.invoker_event(777, md5=LAUNCHER.INVOKER_MD5)])
                with self.assertRaisesRegex(ValueError, 'exactly one new invoker'):
                    LAUNCHER.validate_reactivation(cold, extra, app, app_pid=T.APP_PID)
            with self.subTest(app=app, case='altered-cold-event-digest'):
                # Both samples pass validate_state (live invoker without an
                # audit digest is allowed), but the immutable audit changed.
                after = self.summary(
                    app, invoker_pids=[T.INVOKER_PID, fresh],
                    extra=[T.invoker_event(fresh, md5=LAUNCHER.INVOKER_MD5)],
                    cold_digest=False)
                with self.assertRaisesRegex(ValueError, 'stale or reordered'):
                    LAUNCHER.validate_reactivation(cold, after, app, app_pid=T.APP_PID)

    def test_invalid_pid_and_duplicate_grant_are_rejected_by_sample_validation(self):
        for app, state_helper in (('calc', T.calc_state), ('notes', T.notes_state)):
            with self.subTest(app=app, case='zero-pid'):
                bad = state_helper(
                    app_pid=T.APP_PID,
                    compat=[T.invoker_event(T.INVOKER_PID), T.app_event(app, T.APP_PID),
                            'N00_LAUNCHER_COMPAT event=invoker value=0 '
                            f'exe_md5={LAUNCHER.INVOKER_MD5}'])
                with self.assertRaisesRegex(ValueError, 'not positive'):
                    LAUNCHER.validate_state(bad, app=app, app_pid=T.APP_PID)
            with self.subTest(app=app, case='negative-pid'):
                bad = state_helper(
                    app_pid=T.APP_PID,
                    compat=[T.invoker_event(T.INVOKER_PID), T.app_event(app, T.APP_PID),
                            'N00_LAUNCHER_COMPAT event=invoker value=-9 '
                            f'exe_md5={LAUNCHER.INVOKER_MD5}'])
                with self.assertRaisesRegex(ValueError, 'not positive'):
                    LAUNCHER.validate_state(bad, app=app, app_pid=T.APP_PID)
            with self.subTest(app=app, case='duplicate-grant'):
                bad = state_helper(
                    app_pid=T.APP_PID,
                    compat=[T.invoker_event(T.INVOKER_PID), T.app_event(app, T.APP_PID),
                            T.app_event(app, T.APP_PID)])
                with self.assertRaisesRegex(ValueError, 'exactly one adapter app grant'):
                    LAUNCHER.validate_state(bad, app=app, app_pid=T.APP_PID)


    def test_reactivation_pid_already_live_in_before_observation_is_rejected(self):
        for app in ('calc', 'notes'):
            with self.subTest(app=app):
                fresh = self.fresh_pid(app)
                before = self.summary(app, invoker_pids=[T.INVOKER_PID, fresh])
                after = self.summary(
                    app, invoker_pids=[T.INVOKER_PID, fresh],
                    extra=[T.invoker_event(fresh, md5=LAUNCHER.INVOKER_MD5)])
                self.assertTrue(after['invoker_events'][-1]['live'])
                with self.assertRaisesRegex(ValueError, 'was already live earlier'):
                    LAUNCHER.validate_reactivation(before, after, app, app_pid=T.APP_PID)
                with self.assertRaisesRegex(ValueError, 'was live earlier'):
                    LAUNCHER.validate_audit_history(
                        [('returned', before), ('reopened', after)], app,
                        app_pid=T.APP_PID, reactivation='reopened')


class CalculatorAuditHistoryTests(unittest.TestCase):
    """Ordered cumulative Calculator audit history across all observations."""

    def reopened_state(self, live, *, extra=(), compat=None):
        fresh = T.REOPEN_INVOKER_PID
        events = ([T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                   T.invoker_event(fresh, md5=LAUNCHER.INVOKER_MD5)]
                  if compat is None else list(compat))
        pids = [T.INVOKER_PID] + ([fresh] if live else [])
        return T.calc_state(app_pid=T.APP_PID, invoker_pids=pids,
                            compat=events + list(extra))

    def validate(self, serial):
        return T.CALC.validate_serial(serial, T.CALC_HOME, launcher_mode='original',
                                      launcher_pid=T.DAEMON_PID)

    def test_live_then_exited_reactivation_invoker_is_accepted(self):
        serial = T.calc_serial(states={'reopened': {'state': self.reopened_state(True)},
                                       'final': {'state': self.reopened_state(False)}})
        result = self.validate(serial)
        self.assertEqual(result['reactivation']['invoker_pid'], T.REOPEN_INVOKER_PID)
        self.assertTrue(result['reactivation']['live'])
        self.assertTrue(result['same_instance_resumed'])
        # The per-sample live flags really do differ between the two stages;
        # the immutable audit fields are what the cross-observation check uses.
        self.assertNotEqual(result['launcher_stages']['final']['invoker_events'],
                            result['launcher_stages']['reopened']['invoker_events'])
        self.assertEqual(result['launcher_stages']['final']['invoker_events'][-1]['pid'],
                         result['launcher_stages']['reopened']['invoker_events'][-1]['pid'])

    def test_missing_repeated_and_invalid_activation_events_are_rejected(self):
        old_state = T.calc_state(app_pid=T.APP_PID)
        missing = T.calc_serial(states={'reopened': {'state': old_state},
                                        'final': {'state': old_state}})
        with self.assertRaisesRegex(ValueError, 'exactly one new invoker'):
            self.validate(missing)
        repeated_state = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                    T.invoker_event(T.INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
        repeated = T.calc_serial(states={'reopened': {'state': repeated_state},
                                         'final': {'state': repeated_state}})
        with self.assertRaises(ValueError):
            self.validate(repeated)
        for value in (0, -1):
            with self.subTest(value=value):
                invalid_state = T.calc_state(
                    app_pid=T.APP_PID,
                    compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                            f'N00_LAUNCHER_COMPAT event=invoker value={value} '
                            f'exe_md5={LAUNCHER.INVOKER_MD5}'])
                with self.assertRaisesRegex(ValueError, 'not positive'):
                    self.validate(T.calc_serial(
                        states={'reopened': {'state': invalid_state},
                                'final': {'state': invalid_state}}))
        stale_state = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.REOPEN_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5),
                    T.app_event('calc', T.APP_PID)])
        with self.assertRaisesRegex(ValueError, 'lost or reordered'):
            self.validate(T.calc_serial(states={'reopened': {'state': stale_state},
                                                'final': {'state': stale_state}}))

    def test_added_or_altered_audit_events_are_rejected(self):
        fresh = T.REOPEN_INVOKER_PID
        # An extra event after the final return to Home.
        extra_final = T.calc_serial(states={'final': {'state': self.reopened_state(
            False, extra=[T.invoker_event(777, md5=LAUNCHER.INVOKER_MD5)])}})
        with self.assertRaisesRegex(ValueError, 'unexpected launcher audit event before the re-tap'):
            self.validate(extra_final)
        # Two new events at the re-tap instead of one.
        two_new = self.reopened_state(False, extra=[T.invoker_event(778, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaisesRegex(ValueError, 'exactly one new invoker'):
            self.validate(T.calc_serial(states={'reopened': {'state': two_new},
                                                'final': {'state': two_new}}))
        # The immutable audit differs for an otherwise valid sample: the cold
        # invoker event records a digest only in the sum observation.
        altered = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID, md5=LAUNCHER.INVOKER_MD5),
                    T.app_event('calc', T.APP_PID)])
        with self.assertRaisesRegex(ValueError, 'lost or reordered'):
            self.validate(T.calc_serial(states={'sum': {'state': altered}}))
        # Event order changed in a later observation.
        reordered = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.app_event('calc', T.APP_PID), T.invoker_event(T.INVOKER_PID)])
        with self.assertRaisesRegex(ValueError, 'lost or reordered'):
            self.validate(T.calc_serial(states={'sum': {'state': reordered}}))
        # The reopened activation records PID 778; final changes it to 779.
        changed_final = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                    T.invoker_event(779, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaisesRegex(ValueError, 'lost or reordered'):
            self.validate(T.calc_serial(states={'final': {'state': changed_final}}))

    def test_lost_history_and_pid_reappearance_are_rejected(self):
        # Removing the cold invoker event breaks the per-sample invoker check.
        no_invoker = T.calc_state(app_pid=T.APP_PID,
                                  compat=[T.app_event('calc', T.APP_PID)])
        with self.assertRaisesRegex(ValueError, 'no verified invoker credential request'):
            self.validate(T.calc_serial(states={'returned': {'state': no_invoker}}))
        # Replacing the cumulative history at returned is a lost/reordered history.
        other = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.REOPEN_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5),
                    T.app_event('calc', T.APP_PID)])
        with self.assertRaisesRegex(ValueError, 'lost or reordered'):
            self.validate(T.calc_serial(states={'returned': {'state': other}}))
        # The future re-tap PID is used in an earlier observation and then
        # disappears at returned: the ordered history cannot shrink.
        early = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                    T.invoker_event(T.REOPEN_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaises(ValueError):
            self.validate(T.calc_serial(states={'sum': {'state': early}}))
        # The same PID stays in the history and is then offered again as "fresh".
        with self.assertRaises(ValueError):
            self.validate(T.calc_serial(states={
                'sum': {'state': early}, 'returned': {'state': early},
                'reopened': {'state': early}, 'final': {'state': early}}))

    def test_initial_history_and_reopened_focus_are_still_strict(self):
        # The first application observation must be exactly one invoker
        # activation plus one app grant (a second event cannot hide from the
        # initial history check even when validate_state accepts the sample).
        extra_open = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                    T.invoker_event(777, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaisesRegex(
                ValueError, 'initial application observation must hold one invoker activation'):
            self.validate(T.calc_serial(states={'opened': {'state': extra_open}}))
        with self.assertRaisesRegex(ValueError, 'wrong foreground window after Calculator input'):
            self.validate(T.calc_serial(states={
                'reopened': {'active': T.CALC_HOME['home_window']}}))

    def test_earlier_live_invoker_and_home_pid_collision_are_rejected(self):
        # The future activation invoker is already a live process at returned
        # while its first audit event only appears at the re-tap.
        early_live = T.calc_state(
            app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID, T.REOPEN_INVOKER_PID])
        with self.assertRaisesRegex(ValueError, 'was live earlier'):
            self.validate(T.calc_serial(states={'returned': {'state': early_live}}))
        # A still-running Home PID cannot stand in for an exited invoker with
        # the pinned digest: the Home PID is excluded in the sample identity
        # check even though Home is not an applauncherd child process.
        home_as_dead_invoker = T.calc_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                    T.invoker_event(T.HOME_PID, md5=LAUNCHER.INVOKER_MD5)])
        for stage in ('reopened', 'final'):
            with self.subTest(stage=stage, case='dead'):
                with self.assertRaisesRegex(ValueError, 'collides with the Home process'):
                    self.validate(T.calc_serial(states={stage: {'state': home_as_dead_invoker}}))
        home_as_live_invoker = T.calc_state(
            app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID, T.HOME_PID],
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                    T.invoker_event(T.HOME_PID)])
        with self.assertRaisesRegex(ValueError, 'collides with the Home process'):
            self.validate(T.calc_serial(states={'opened': {'state': home_as_live_invoker}}))

    def test_initial_before_live_invoker_pid_cannot_become_fresh_retap(self):
        # The audit period's initial snapshot can already hold a live invoker
        # process with no audit event yet.  Its PID must be in the earlier
        # live set, so a re-tap cannot present it as a fresh activation.
        def validate_before(pid):
            before = T.initial_state(include_invoker=True, invoker_pids=[pid])
            return self.validate(T.calc_serial(states={'before': {'state': before}}))

        with self.assertRaisesRegex(ValueError, 'was live earlier'):
            validate_before(T.REOPEN_INVOKER_PID)
        # Control: a different invoker that was live at 'before' and never
        # reused does not block the genuine fresh re-tap.
        result = validate_before(T.INVOKER_PID + 1000)
        self.assertEqual(result['reactivation']['invoker_pid'], T.REOPEN_INVOKER_PID)
        self.assertFalse(result['reactivation']['live'])

    def test_notes_startup_live_pid_does_not_leak_across_the_reset(self):
        start = T.initial_state(include_invoker=True,
                                invoker_pids=[T.REOPEN_INVOKER_PID]) + b'\n'
        startup = T.LAUNCHER.validate_start(start)
        notes_log = start + T.keyboard_serial() + T.keyboard_resume_stage()
        notes = KEYBOARD.validate_resume(
            notes_log, T.NOTES_HOME, T.APP_PID, '00000020',
            launcher_mode='original', launcher_pid=startup['daemon_pid'])
        self.assertEqual(notes['activation']['invoker_pid'], T.RESUME_INVOKER_PID)
        # The Notes-period startup PID is not carried into Calculator's new
        # audit period, whose own initial snapshot is the empty 'before' state.
        result = self.validate(notes_log + T.calc_serial())
        self.assertEqual(result['reactivation']['invoker_pid'], T.REOPEN_INVOKER_PID)

    def test_duplicate_app_grant_is_rejected_in_every_observation(self):
        serial = T.calc_serial()
        app_line = T.app_event('calc', T.APP_PID).encode() + b'\n'
        duplicate = serial.replace(app_line, app_line * 2)
        self.assertNotEqual(duplicate, serial)
        with self.assertRaisesRegex(ValueError, 'exactly one adapter app grant'):
            self.validate(duplicate)

    def test_audit_period_resets_between_notes_and_calculator(self):
        # Both validators ignore the other application's blocks; the Calculator
        # period starts from the initial state with an emptyCompat audit list.
        combined = T.keyboard_serial() + T.keyboard_resume_stage() + T.calc_serial()
        self.assertEqual(self.validate(combined)['pid'], T.APP_PID)
        self.assertEqual(T.calc_serial().count(b'N00_LAUNCHER_COMPAT'), 12)
        # Audit events left from the Notes period must not appear in the
        # Calculator audit period: its initial state must be event-free.
        polluted = T.calc_serial(states={'before': {'state': T.initial_state(
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID)])}})
        with self.assertRaisesRegex(ValueError, 'unexpected launcher adapter event before app launch'):
            self.validate(polluted)
        # A Notes grant in a Calculator observation is rejected as another app.
        with self.assertRaisesRegex(ValueError, 'unexpected adapter grant for another application'):
            self.validate(T.calc_serial(states={'opened': {'state': T.calc_state(
                compat=[T.invoker_event(T.INVOKER_PID), T.app_event('calc', T.APP_PID),
                        T.app_event('notes', T.APP_PID)])}}))


class NotesAuditHistoryTests(unittest.TestCase):
    """Ordered cumulative Notes audit history across keyboard + resume."""

    def run_resume(self, serial=None, resume_state=None):
        resume = (T.keyboard_resume_stage(state=resume_state)
                  if resume_state is not None else T.keyboard_resume_stage())
        return KEYBOARD.validate_resume(
            (serial or T.keyboard_serial()) + resume, T.NOTES_HOME, T.APP_PID, '00000020',
            launcher_mode='original', launcher_pid=T.DAEMON_PID)

    def test_serial_must_show_a_fresh_activation_and_accepts_exited_evidence(self):
        good = self.run_resume()
        self.assertEqual(good['activation']['invoker_pid'], T.RESUME_INVOKER_PID)
        self.assertTrue(good['activation']['live'])
        with self.assertRaisesRegex(ValueError, 'exactly one new invoker'):
            self.run_resume(resume_state=T.notes_state(app_pid=T.APP_PID))
        repeated_state = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID],
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(T.INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaises(ValueError):
            self.run_resume(resume_state=repeated_state)
        stale_state = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=[T.RESUME_INVOKER_PID],
            compat=[T.invoker_event(T.RESUME_INVOKER_PID),
                    T.app_event('notes', T.APP_PID)])
        with self.assertRaisesRegex(ValueError, 'lost or reordered'):
            self.run_resume(resume_state=stale_state)
        for value in (0, -1):
            with self.subTest(value=value):
                invalid_state = T.notes_state(
                    app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID],
                    compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                            f'N00_LAUNCHER_COMPAT event=invoker value={value} '
                            f'exe_md5={LAUNCHER.INVOKER_MD5}'])
                with self.assertRaisesRegex(ValueError, 'not positive'):
                    self.run_resume(resume_state=invalid_state)
        extra_grant_state = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID, T.RESUME_INVOKER_PID],
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(T.RESUME_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5),
                    T.app_event('notes', T.APP_PID)])
        with self.assertRaisesRegex(ValueError, 'exactly one adapter app grant'):
            self.run_resume(resume_state=extra_grant_state)
        # The activation invoker may exit after the re-tap with its pinned
        # digest recorded; the fresh event is then a dead-process activation.
        exited_state = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID],
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(T.RESUME_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
        exited = self.run_resume(resume_state=exited_state)
        self.assertFalse(exited['activation']['live'])
        self.assertEqual(exited['activation']['invoker_pid'], T.RESUME_INVOKER_PID)
        # An exited invoker without the recorded pinned digest is not evidence.
        no_digest_state = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID],
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(T.RESUME_INVOKER_PID)])
        with self.assertRaisesRegex(ValueError, 'not a live invoker'):
            self.run_resume(resume_state=no_digest_state)

    def test_earlier_live_invoker_and_home_pid_collision_are_rejected(self):
        early_live = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID, T.RESUME_INVOKER_PID])
        with self.assertRaisesRegex(ValueError, 'was live earlier'):
            self.run_resume(serial=T.keyboard_serial(states={'returned': {'state': early_live}}))
        home_as_dead_invoker = T.notes_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(T.HOME_PID, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaisesRegex(ValueError, 'collides with the Home process'):
            self.run_resume(resume_state=home_as_dead_invoker)
        home_as_live_invoker = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID, T.HOME_PID],
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(T.HOME_PID)])
        with self.assertRaisesRegex(ValueError, 'collides with the Home process'):
            self.run_resume(resume_state=home_as_live_invoker)

    def test_startup_live_invoker_pid_cannot_become_fresh_retap(self):
        # The launcher startup snapshot precedes the keyboard observations and
        # has no app or audit event; its live invoker PIDs seed the period.
        def validate_with_startup(pid):
            start = T.initial_state(include_invoker=True, invoker_pids=[pid]) + b'\n'
            startup = T.LAUNCHER.validate_start(start)
            log = start + T.keyboard_serial() + T.keyboard_resume_stage()
            return KEYBOARD.validate_resume(
                log, T.NOTES_HOME, T.APP_PID, '00000020',
                launcher_mode='original', launcher_pid=startup['daemon_pid'])

        with self.assertRaisesRegex(ValueError, 'was live earlier'):
            validate_with_startup(T.RESUME_INVOKER_PID)
        # Control: another invoker live at startup is allowed when the re-tap
        # uses a genuinely fresh PID, and the activation can still exit later.
        result = validate_with_startup(T.INVOKER_PID + 1000)
        self.assertEqual(result['activation']['invoker_pid'], T.RESUME_INVOKER_PID)
        self.assertTrue(result['activation']['live'])

    def test_duplicate_grants_lost_history_and_pid_reappearance_are_rejected(self):
        extra_empty = T.notes_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(777, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaisesRegex(
                ValueError, 'initial application observation must hold one invoker activation'):
            self.run_resume(serial=T.keyboard_serial(states={'empty': {'state': extra_empty}}))
        app_line = T.app_event('notes', T.APP_PID).encode() + b'\n'
        duplicate = T.keyboard_serial().replace(app_line, app_line * 2)
        with self.assertRaisesRegex(ValueError, 'exactly one adapter app grant'):
            self.run_resume(serial=duplicate)
        resume_with_dup = T.keyboard_resume_stage().replace(app_line, app_line * 2)
        with self.assertRaisesRegex(ValueError, 'exactly one adapter app grant'):
            KEYBOARD.validate_resume(T.keyboard_serial() + resume_with_dup, T.NOTES_HOME,
                                     T.APP_PID, '00000020', launcher_mode='original',
                                     launcher_pid=T.DAEMON_PID)
        # Remove the cold invoker event from the returned observation.
        no_invoker = T.notes_state(app_pid=T.APP_PID,
                                   compat=[T.app_event('notes', T.APP_PID)])
        with self.assertRaisesRegex(ValueError, 'no verified invoker credential request'):
            self.run_resume(serial=T.keyboard_serial(states={'returned': {'state': no_invoker}}))
        # The future re-tap PID appears in an earlier observation, then the
        # history is lost at returned: both the early addition and the shrink
        # are outside the ordered cumulative history.
        early = T.notes_state(
            app_pid=T.APP_PID,
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(T.RESUME_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaises(ValueError):
            self.run_resume(serial=T.keyboard_serial(states={'saved': {'state': early}}))
        with self.assertRaises(ValueError):
            self.run_resume(serial=T.keyboard_serial(states={
                'saved': {'state': early}, 'again': {'state': early}}))
        # The PID stays in history and is offered again as a "fresh" re-tap.
        with self.assertRaises(ValueError):
            self.run_resume(serial=T.keyboard_serial(states={
                'saved': {'state': early}, 'again': {'state': early},
                'returned': {'state': early}}))
        # Extra invoker event appended at the re-tap (two new events).
        two_new = T.notes_state(
            app_pid=T.APP_PID, invoker_pids=[T.INVOKER_PID, T.RESUME_INVOKER_PID],
            compat=[T.invoker_event(T.INVOKER_PID), T.app_event('notes', T.APP_PID),
                    T.invoker_event(T.RESUME_INVOKER_PID, md5=LAUNCHER.INVOKER_MD5),
                    T.invoker_event(777, md5=LAUNCHER.INVOKER_MD5)])
        with self.assertRaisesRegex(ValueError, 'exactly one new invoker'):
            self.run_resume(resume_state=two_new)


class CalculatorWindowTests(unittest.TestCase):
    """Mapped Calculator windows are counted by PID/class before geometry."""

    CALC_WINDOW = (b'N00_X11_WINDOW id=00a00002 map=2 geometry=864x480+0+0 '
                   b'pid=600 class=63616c630043616c6300\n')
    CALC_CLIENTS = b'N00_X11_CLIENTS 00800002,00a00002\n'

    def reopened_with(self, extra_row=b'', clients=None):
        serial = T.calc_serial()
        if extra_row:
            serial = T.mutate_between(serial, *T.calc_segment('reopened'),
                                      self.CALC_WINDOW, extra_row + self.CALC_WINDOW)
        if clients is not None:
            serial = T.mutate_between(serial, *T.calc_segment('reopened'),
                                      self.CALC_CLIENTS, clients)
        return serial

    def validate(self, serial):
        return T.CALC.validate_serial(serial, T.CALC_HOME, launcher_mode='original',
                                      launcher_pid=T.DAEMON_PID)

    def test_second_mapped_calculator_window_is_rejected_for_any_geometry(self):
        for geometry in ('854x480+0+0', '864x480+-8+0', '864x480+0+-8', '480x864+0+0'):
            with self.subTest(geometry=geometry):
                row = (f'N00_X11_WINDOW id=00b00002 map=2 geometry={geometry} '
                       f'pid=600 class=63616c630043616c6300\n').encode()
                serial = self.reopened_with(
                    row, clients=b'N00_X11_CLIENTS 00800002,00b00002,00a00002\n')
                with self.assertRaisesRegex(ValueError, 'duplicate Calculator window'):
                    self.validate(serial)

    def test_unmapped_helper_window_is_ignored(self):
        row = (b'N00_X11_WINDOW id=00b00002 map=0 geometry=432x192+-8+0 '
               b'pid=600 class=63616c630043616c6300\n')
        result = self.validate(self.reopened_with(row))
        self.assertTrue(result['same_instance_resumed'])
        self.assertEqual(result['window'], '00a00002')

    def test_single_wrong_geometry_and_unmanaged_window_are_rejected(self):
        wrong = (b'N00_X11_WINDOW id=00a00002 map=2 geometry=854x480+0+0 '
                 b'pid=600 class=63616c630043616c6300\n')
        serial = T.mutate_between(T.calc_serial(), *T.calc_segment('reopened'),
                                  self.CALC_WINDOW, wrong)
        with self.assertRaisesRegex(ValueError, 'geometry changed'):
            self.validate(serial)
        unmanaged = self.reopened_with(clients=b'N00_X11_CLIENTS 00800002\n')
        with self.assertRaisesRegex(ValueError, 'Calculator is not managed'):
            self.validate(unmanaged)

    def test_stacking_order_still_requires_the_calculator_window_topmost(self):
        serial = self.reopened_with(clients=b'N00_X11_CLIENTS 00a00002,00800002\n')
        with self.assertRaisesRegex(ValueError, 'wrong foreground window'):
            self.validate(serial)


if __name__ == '__main__':
    unittest.main()
