import io
import unittest
from contextlib import redirect_stderr

from src.distrealms.cli import arguments


class SpectatorCLITests(unittest.TestCase):
    def test_spectator_accepts_speed_perspective_and_screenshot(self):
        _, args = arguments(
            ['--spectate', '--speed', '4', '--perspective', '2', '--screenshot', 'bots.png']
        )
        self.assertTrue(args.spectate)
        self.assertEqual((args.speed, args.perspective, args.players), (4, '2', 2))

    def test_spectator_settings_require_spectator_mode(self):
        for options in (
            ['--speed', '4'],
            ['--perspective', '1'],
            ['--spectate', '--players', '3'],
            ['--spectate', '--join'],
            ['--spectate', '--speed', '0'],
        ):
            with (
                self.subTest(options=options),
                redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as error,
            ):
                arguments(options)
            self.assertEqual(error.exception.code, 2)

    def test_default_launch_opens_menu_and_explicit_modes_bypass_it(self):
        _, args = arguments(['--seed', '42', '--radius', '5'])
        self.assertTrue(args.menu)
        for mode in (
            '--vs-bot',
            '--sandbox',
            '--preview',
            '--spectate',
            '--test-match',
            '--host',
            '--join',
        ):
            with self.subTest(mode=mode):
                _, args = arguments([mode])
                self.assertFalse(args.menu)
        _, args = arguments(['--screenshot', 'world.png'])
        self.assertFalse(args.menu)
        _, args = arguments(['--menu', '--screenshot', 'menu.png'])
        self.assertTrue(args.menu)

    def test_player_versus_bot_has_two_players_and_rejects_spectator_controls(self):
        _, args = arguments(['--vs-bot', '--seed', '42'])
        self.assertTrue(args.vs_bot)
        self.assertFalse(args.menu)
        for options in (
            ['--vs-bot', '--players', '3'],
            ['--vs-bot', '--spectate'],
            ['--vs-bot', '--speed', '2'],
        ):
            with (
                self.subTest(options=options),
                redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                arguments(options)
