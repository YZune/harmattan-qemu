import importlib.util
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import threading
import time
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('startup', SCRIPTS / 'arm64-startup.py')
STARTUP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STARTUP)


def log(released=False):
    # Synthetic state-machine fixture, not real touchscreen evidence.
    value = (b'N00_STARTUP_INPUT_HELD pid=123\n'
             b'N00_STARTUP_INPUT_CHECK tag=home pid=123 buttons=0 keys=0 motions=0\n'
             b'N00_STARTUP_INPUT_CHECK tag=settled pid=123 buttons=4 keys=0 motions=2\n'
             b'N00_STARTUP_INPUT_CHECK tag=final pid=123 buttons=4 keys=0 motions=2\n')
    if released:
        value += (b'N00_STARTUP_INPUT_RELEASE_REQUEST pid=123\n'
                  b'N00_STARTUP_INPUT_RELEASED pid=123 buttons=4 keys=0 motions=2\n')
    return value


class StartupTests(unittest.TestCase):
    def test_held_then_released_after_real_input(self):
        self.assertFalse(STARTUP.validate(log(), exercised=True)['released'])
        self.assertTrue(STARTUP.validate(log(True), released=True, exercised=True)['released'])
        self.assertEqual(STARTUP.validate(log())['early_button_events'], 4)

    def test_early_missing_duplicate_or_changed_guard_fails(self):
        for bad in (b'', log(True), log() + b'unknown warning\n', log().replace(b'HELD', b'FAILED'),
                    log().replace(b'tag=settled', b'tag=home'), log().replace(b'pid=123', b'pid=124', 1),
                    log().replace(b'tag=final pid=123 buttons=4', b'tag=final pid=123 buttons=0')):
            with self.subTest(log=bad), self.assertRaises(ValueError):
                STARTUP.validate(bad)

    def test_unexercised_guard_is_not_real_input_acceptance(self):
        with self.assertRaises(ValueError):
            STARTUP.validate(log().replace(b'buttons=4', b'buttons=0'), exercised=True)

    def test_release_must_be_unique_acknowledged_same_process(self):
        for bad in (log(), log(True) + log(True), log(True).replace(b'RELEASED', b'FAILED'),
                    log(True).replace(b'RELEASE_REQUEST', b'ignored'),
                    log(True).replace(b'RELEASED pid=123', b'RELEASED pid=124')):
            with self.subTest(log=bad), self.assertRaises(ValueError):
                STARTUP.validate(bad, released=True)

    def test_controller_releases_only_after_full_startup_checks(self):
        source = (SCRIPTS / 'diagnose-arm64-shell.py').read_text()
        start = source.index('            if args.interactive:\n')
        interactive = source[start:source.index('            # quit joins', start)]
        release = interactive.index('release=True')
        self.assertLess(interactive.index('validate_desktop_serial'), release)
        self.assertLess(interactive.index('validate_host'), release)
        self.assertLess(interactive.index("not home_frames['content_equal']"), release)
        self.assertIn('not settled_matches_readiness', interactive)
        self.assertLess(interactive.index('not settled_matches_readiness'), release)
        self.assertGreater(interactive.index("print(f'READY:"), release)
        self.assertIn("if args.exercise_startup_input:\n                    serial.sendall(b'export N00_UI_SETTLED_SLEEP=5\\n')", source)

    def test_settled_phase_skips_duplicate_sleep_only_for_non_input_ready_waits(self):
        source = (SCRIPTS / 'diagnose-shell-guest.sh').read_text()
        validation = re.search(r'^case \$\{N00_UI_READY_WAITS:-0\}.*?^case \$\{N00_UI_SETTLED_SLEEP:-\}[^\n]*\n',
                               source, re.M | re.S).group()
        settled = re.search(r'^    settled\)\n.*?^        ;;', source, re.M | re.S).group()
        body = settled.split('settled)\n', 1)[1].rsplit('\n        ;;', 1)[0]
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / 'trace'
            script = (
                'set -eu\n' + validation +
                'sleep() { printf "sleep:%s\\n" "$*" >> "$TRACE"; }\n'
                'report_processes() { printf "processes\\n" >> "$TRACE"; }\n'
                'pidof() { printf "123\\n"; }\n'
                'report_systemui() { printf "systemui\\n" >> "$TRACE"; }\n'
                'report_animations() { printf "animations\\n" >> "$TRACE"; }\n'
                'perl() { printf "x11\\n" >> "$TRACE"; }\n'
                'report_splash() { printf "splash\\n" >> "$TRACE"; }\n'
                'check_startup_input() { printf "input:%s\\n" "$*" >> "$TRACE"; }\n' +
                body + '\n'
            )
            base_env = {'PATH': '/usr/bin:/bin', 'TRACE': str(trace),
                        'N00_UI_SYSTEMUI': '1', 'N00_UI_ANIMATIONS': '1'}
            for overrides, expected_sleeps in (
                ({}, ['sleep:5']),
                ({'N00_UI_READY_WAITS': '0'}, ['sleep:5']),
                ({'N00_UI_READY_WAITS': '1'}, []),
                ({'N00_UI_READY_WAITS': '1', 'N00_UI_SETTLED_SLEEP': '5'}, ['sleep:5']),
                ({'N00_UI_READY_WAITS': '0', 'N00_UI_SETTLED_SLEEP': '0'}, []),
            ):
                with self.subTest(overrides=overrides):
                    trace.write_text('')
                    result = subprocess.run(['/bin/sh', '-c', script],
                                            env={**base_env, **overrides},
                                            capture_output=True, text=True, timeout=3)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    calls = trace.read_text().splitlines()
                    self.assertEqual([item for item in calls if item.startswith('sleep:')], expected_sleeps)
                    self.assertEqual([item for item in calls if not item.startswith('sleep:')],
                                     ['processes', 'systemui', 'animations', 'x11', 'input:settled'])
            for bad in ({'N00_UI_SETTLED_SLEEP': '1'}, {'N00_UI_SETTLED_SLEEP': 'invalid'}):
                result = subprocess.run(['/bin/sh', '-c', script], env={**base_env, **bad},
                                        capture_output=True, text=True, timeout=3)
                self.assertEqual(result.returncode, 2)

    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'requires POSIX FIFOs')
    def test_startup_input_fifo_wait_observes_response_without_one_second_sleep(self):
        source = (SCRIPTS / 'diagnose-shell-guest.sh').read_text()
        helpers = re.search(r'^wait_startup_input\(\) \{\n.*?^check_startup_input\(\) \{\n.*?^\}',
                            source, re.M | re.S).group()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fifo = root / 'control'
            guard_log = root / 'guard.log'
            os.mkfifo(fifo, 0o600)
            guard_log.write_text('N00_STARTUP_INPUT_HELD pid=123\n')
            helpers = (helpers.replace('/tmp/n00-startup-input/control', shlex.quote(str(fifo)))
                              .replace('/tmp/n00-startup-input/guard.log', shlex.quote(str(guard_log))))
            received = []

            def responder():
                fd = os.open(fifo, os.O_RDWR)
                try:
                    command = os.read(fd, 64).decode()
                    received.append(command)
                    time.sleep(0.08)
                    with guard_log.open('a') as handle:
                        handle.write('N00_STARTUP_INPUT_CHECK tag=settled pid=123 buttons=0 keys=0 motions=0\n')
                finally:
                    os.close(fd)

            worker = threading.Thread(target=responder)
            worker.start()
            started = time.monotonic()
            result = subprocess.run(
                ['/bin/sh', '-eu', '-c', helpers + '\ncheck_startup_input settled\n'],
                env={**os.environ, 'N00_UI_STARTUP_GUARD': '1'},
                capture_output=True, text=True, timeout=3)
            elapsed = time.monotonic() - started
            worker.join(timeout=2)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(received, ['check settled\n'])
            self.assertLess(elapsed, 0.7)
            no_reader = subprocess.run(
                ['/bin/sh', '-eu', '-c', helpers + '\ncheck_startup_input home\n'],
                env={**os.environ, 'N00_UI_STARTUP_GUARD': '1'},
                capture_output=True, text=True, timeout=2)
            self.assertNotEqual(no_reader.returncode, 0)
            bad_tag = subprocess.run(
                ['/bin/sh', '-eu', '-c', helpers + '\ncheck_startup_input invalid\n'],
                env={**os.environ, 'N00_UI_STARTUP_GUARD': '1'},
                capture_output=True, text=True, timeout=2)
            self.assertEqual(bad_tag.returncode, 2)


if __name__ == '__main__':
    unittest.main()
