from contextlib import redirect_stderr
import io
import unittest

from src.distrealms.cli import arguments


class SpectatorCLITests(unittest.TestCase):
    def test_spectator_accepts_speed_perspective_and_screenshot(self):
        _, args = arguments(['--spectate', '--speed', '4', '--perspective', '2', '--screenshot', 'bots.png'])
        self.assertTrue(args.spectate)
        self.assertEqual((args.speed, args.perspective, args.players), (4, '2', 2))

    def test_spectator_settings_require_spectator_mode(self):
        for options in (['--speed', '4'], ['--perspective', '1'], ['--spectate', '--players', '3'],
                        ['--spectate', '--join'], ['--spectate', '--speed', '0']):
            with self.subTest(options=options), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                arguments(options)
            self.assertEqual(error.exception.code, 2)

    def test_local_and_preview_defaults_are_preserved(self):
        for options in ([], ['--preview'], ['--test-match'], ['--host'], ['--join']):
            _, args = arguments(options)
            self.assertFalse(args.spectate)
            self.assertEqual(args.speed, 1)
