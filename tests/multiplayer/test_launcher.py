import subprocess
import unittest
from unittest.mock import Mock, patch

from src.distrealms.game.rules import MatchRules
from src.distrealms.multiplayer.launcher import launch_test
from src.distrealms.world.generation import generate_world


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.world = generate_world(42)
        self.rules = MatchRules()
        self.host = Mock(started=False, port=49720)
        self.thread = Mock()
        host_patch = patch('src.distrealms.multiplayer.launcher.LocalHost', return_value=self.host)
        thread_patch = patch(
            'src.distrealms.multiplayer.launcher.threading.Thread', return_value=self.thread
        )
        process_patch = patch('src.distrealms.multiplayer.launcher.subprocess.Popen')
        for patcher in (host_patch, thread_patch, process_patch):
            self.addCleanup(patcher.stop)
        host_patch.start()
        thread_patch.start()
        self.start_process = process_patch.start()

    def test_both_windows_failing_immediately_is_reported(self):
        self.start_process.side_effect = [
            Mock(poll=Mock(return_value=1)),
            Mock(poll=Mock(return_value=1)),
        ]
        with self.assertRaisesRegex(RuntimeError, 'player window could not start'):
            launch_test(self.world, self.rules)
        self.host.stop_event.set.assert_called_once()
        self.thread.join.assert_called_once_with(timeout=3)

    def test_failure_to_launch_second_window_stops_the_first_and_host(self):
        process = Mock(poll=Mock(return_value=None))
        self.start_process.side_effect = [process, OSError('Cannot open window')]
        with self.assertRaisesRegex(OSError, 'Cannot open window'):
            launch_test(self.world, self.rules)
        process.terminate.assert_called_once()
        process.wait.assert_called_once_with(timeout=3)
        self.host.stop_event.set.assert_called_once()
        self.thread.join.assert_called_once_with(timeout=3)

    def test_closing_a_window_before_start_cleans_up_the_other_window(self):
        closed = Mock(poll=Mock(return_value=0))
        remaining = Mock(poll=Mock(return_value=None))
        remaining.wait.side_effect = [subprocess.TimeoutExpired('player', 3), None]
        self.start_process.side_effect = [closed, remaining]
        launch_test(self.world, self.rules)
        closed.terminate.assert_not_called()
        remaining.terminate.assert_called_once()
        remaining.kill.assert_called_once()
        self.host.stop_event.set.assert_called_once()


if __name__ == '__main__':
    unittest.main()
