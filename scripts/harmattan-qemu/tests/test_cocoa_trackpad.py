from pathlib import Path
import os
import platform
import subprocess
import tempfile
import unittest


@unittest.skipUnless(platform.system() == 'Darwin', 'requires native AppKit')
class CocoaTrackpadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory(prefix='n00-trackpad-')
        cls.addClassCleanup(cls.work.cleanup)
        cls.binary = str(Path(cls.work.name) / 'trackpad')
        result = subprocess.run(['clang', '-Wall', '-Wextra', '-Werror',
                                 '-Wno-unused-parameter', '-framework', 'Cocoa',
                                 str(Path(__file__).with_name('trackpad-host.m')),
                                 '-o', cls.binary], capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr)

    def test_native_touch_lifecycle_coordinates_and_input_boundaries(self):
        cases = ('axes', 'momentum', 'stationary', 'cancel', 'bounds', 'resize',
                 'focus', 'gate', 'buttons', 'wheel', 'hit', 'invalid',
                 'ready-file', 'disabled')
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as work:
                env = {key: value for key, value in os.environ.items()
                       if not key.startswith('N00_COCOA_TRACKPAD')}
                if case == 'ready-file':
                    env['N00_COCOA_TRACKPAD_READY'] = str(Path(work) / 'ready')
                if case == 'disabled':
                    env['N00_COCOA_TRACKPAD'] = 'off'
                result = subprocess.run([self.binary, case], env=env,
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(f'PASS: {case}', result.stdout)


if __name__ == '__main__':
    unittest.main()
