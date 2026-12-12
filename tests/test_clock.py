import unittest

from src.distrealms.game.clock import SimulationClock


class ClockTests(unittest.TestCase):
    def test_partial_frames_accumulate_without_losing_time(self):
        clock = SimulationClock()
        steps = sum(clock.advance(elapsed) for elapsed in (33_000_000, 33_000_000, 33_000_000))
        self.assertEqual(steps, 0)
        self.assertEqual(clock.advance(1_000_000), 1)
        self.assertEqual(clock.pending_ns, 0)

    def test_frame_rate_does_not_change_step_count(self):
        for frames in (30, 60, 144):
            clock = SimulationClock()
            boundaries = [i * 1_000_000_000 // frames for i in range(frames + 1)]
            steps = sum(clock.advance(b - a) for a, b in zip(boundaries, boundaries[1:]))
            with self.subTest(frames=frames):
                self.assertEqual(steps, 10)
                self.assertEqual(clock.pending_ns, 0)

    def test_a_long_frame_keeps_all_elapsed_time(self):
        clock = SimulationClock()
        self.assertEqual(clock.advance(2_350_000_000), 23)
        self.assertEqual(clock.advance(50_000_000), 1)

    def test_invalid_time_does_not_change_the_accumulator(self):
        clock = SimulationClock(pending_ns=50)
        for elapsed in (-1, 0.5, float('nan'), True):
            with self.subTest(elapsed=elapsed), self.assertRaises(ValueError):
                clock.advance(elapsed)
        self.assertEqual(clock.pending_ns, 50)


if __name__ == '__main__':
    unittest.main()
