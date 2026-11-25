import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('readiness', ROOT / 'scripts/harmattan-qemu/arm64-readiness.py')
READINESS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(READINESS)


class ReadinessTests(unittest.TestCase):
    def run_frames(self, frames, quiet_seconds=.5, timeout=2, *,
                   prerequisite_at=None, startup_deadline=None):
        elapsed = [0]
        frames = iter(frames)

        def drain(seconds):
            elapsed[0] += seconds

        def valid(frame):
            if frame == 'empty':
                raise ValueError('empty frame')

        with patch.object(READINESS.time, 'monotonic', side_effect=lambda: elapsed[0]):
            prerequisite = None if prerequisite_at is None else lambda: elapsed[0] >= prerequisite_at
            return READINESS.settle(lambda: next(frames, 'empty'), lambda a, b: a == b,
                                    valid, drain, timeout=timeout, quiet_seconds=quiet_seconds,
                                    prerequisite=prerequisite, startup_deadline=startup_deadline)

    def test_requires_three_stable_nonempty_observations(self):
        result = self.run_frames(['empty', 'loading', 'home', 'home', 'home'])
        self.assertEqual(result['samples'], 5)
        self.assertEqual(result['seconds'], 1)

    def test_changed_or_empty_frame_resets_stability(self):
        result = self.run_frames(['home', 'home', 'empty', 'home', 'home', 'home'])
        self.assertEqual(result['samples'], 6)
        result = self.run_frames(['home', 'home', 'loading', 'home', 'home', 'home'])
        self.assertEqual(result['samples'], 6)

    def test_missing_or_unstable_home_times_out(self):
        for frames in ([], ['empty'] * 20, ['home', 'loading'] * 10):
            with self.subTest(frames=frames), self.assertRaises(TimeoutError):
                self.run_frames(frames)

    def test_initially_static_scrollbar_must_finish_fading(self):
        result = self.run_frames(['scrollbar-visible'] * 9 + ['home'] * 21,
                                 quiet_seconds=5, timeout=8)
        self.assertEqual(result['samples'], 30)
        self.assertEqual(result['seconds'], 7.25)

    def test_stable_home_waits_for_the_prerequisite(self):
        result = self.run_frames(['home'] * 9, timeout=.75, prerequisite_at=1.5,
                                 startup_deadline=3)
        self.assertEqual(result['seconds'], 1.5)

    def test_frame_change_at_completion_restarts_the_quiet_period(self):
        result = self.run_frames(['home'] * 4 + ['repainted'] * 3,
                                 prerequisite_at=1, startup_deadline=3)
        self.assertEqual(result['seconds'], 1.5)

    def test_prerequisite_obeys_the_startup_deadline(self):
        with self.assertRaisesRegex(TimeoutError, 'startup prerequisite did not finish'):
            self.run_frames(['home'] * 8, prerequisite_at=2, startup_deadline=1.25)

    def test_home_retains_its_timeout_after_the_prerequisite(self):
        with self.assertRaisesRegex(TimeoutError, 'original Home did not stay'):
            self.run_frames(['empty'] * 9 + ['home'] * 3, timeout=.75, prerequisite_at=1,
                            startup_deadline=4)


if __name__ == '__main__':
    unittest.main()
