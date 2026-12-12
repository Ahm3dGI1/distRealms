import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame

from src.distrealms import app
from src.distrealms.cli import arguments
from src.distrealms.game.match import Match
from src.distrealms.game.solo import SoloMatch
from src.distrealms.view.menu import MODES
from src.distrealms.world.generation import generate_world


class AppExitTests(unittest.TestCase):
    def test_menu_settings_reach_the_launched_match(self):
        games = []

        def create_game(world, rules):
            game = SoloMatch(world, rules)
            games.append(game)
            return game

        def key(value):
            return pygame.event.Event(pygame.KEYDOWN, key=value)

        settings = [key(pygame.K_TAB)] * len(MODES)
        settings += [
            key(pygame.K_DELETE),
            pygame.event.Event(pygame.TEXTINPUT, text='105'),
            key(pygame.K_TAB),
        ]
        settings += [key(pygame.K_LEFT)] * 4
        settings += [key(pygame.K_TAB), key(pygame.K_RIGHT), key(pygame.K_RETURN)]
        events = [settings, [key(pygame.K_ESCAPE)], [pygame.event.Event(pygame.QUIT)]]
        with (
            patch('sys.argv', ['main.py']),
            patch('pygame.event.get', side_effect=events),
            patch('src.distrealms.app.SoloMatch', side_effect=create_game),
        ):
            app.main()
        self.assertEqual(len(games), 1)
        self.assertEqual(games[0].state.world.seed, 105)
        self.assertEqual(games[0].state.world.radius, 5)
        self.assertEqual(games[0].rules.report_loss_percent, 15)

    def test_viewer_initialization_failure_closes_the_connected_client_and_display(self):
        world = generate_world(42, 5)
        remote = Mock(world=world, view=Match(world).view_for(0))
        remote.view_for.return_value = remote.view
        _, args = arguments(['--join'])
        with (
            patch('src.distrealms.app.MatchClient', return_value=remote),
            patch(
                'src.distrealms.app.PlayerViewer',
                side_effect=RuntimeError('Could not load artwork.'),
            ),
            patch('pygame.quit', wraps=pygame.quit) as quit_game,
        ):
            with self.assertRaisesRegex(RuntimeError, 'Could not load artwork'):
                app.run_game(args)
        remote.close.assert_called_once()
        quit_game.assert_called_once()
        self.assertFalse(pygame.display.get_init())

    def test_menu_initialization_failure_closes_the_display(self):
        _, args = arguments([])
        with (
            patch(
                'src.distrealms.app.MenuView', side_effect=RuntimeError('Could not create menu.')
            ),
            patch('pygame.quit', wraps=pygame.quit) as quit_game,
        ):
            with self.assertRaisesRegex(RuntimeError, 'Could not create menu'):
                app.show_menu(args)
        quit_game.assert_called_once()
        self.assertFalse(pygame.display.get_init())

    def test_ctrl_c_exits_spectator_without_a_traceback_and_closes_pygame(self):
        with (
            patch('sys.argv', ['main.py', '--spectate', '--seed', '42', '--radius', '5']),
            patch('pygame.event.get', side_effect=KeyboardInterrupt),
            patch('pygame.quit', wraps=pygame.quit) as quit_game,
        ):
            app.main()
        quit_game.assert_called_once()
        self.assertFalse(pygame.display.get_init())

    def test_escape_from_a_match_returns_to_menu(self):
        events = [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)]
        with (
            patch('sys.argv', ['main.py', '--sandbox', '--seed', '42', '--radius', '5']),
            patch('pygame.event.get', return_value=events),
            patch('src.distrealms.app.show_menu', return_value=False) as menu,
        ):
            app.main()
        menu.assert_called_once()
        self.assertFalse(pygame.display.get_init())

    def test_menu_quit_does_not_create_a_match(self):
        with (
            patch('sys.argv', ['main.py']),
            patch('src.distrealms.app.show_menu', return_value=False),
            patch('src.distrealms.app.run_game') as run_game,
        ):
            app.main()
        run_game.assert_not_called()

    def test_menu_launch_failure_returns_to_menu_with_the_error(self):
        with (
            patch('sys.argv', ['main.py']),
            patch('src.distrealms.app.show_menu', side_effect=[True, False]) as menu,
            patch(
                'src.distrealms.app.run_game',
                side_effect=RuntimeError('Could not open player windows.'),
            ),
        ):
            app.main()
        self.assertEqual(menu.call_count, 2)
        self.assertEqual(menu.call_args.args[1], 'Could not open player windows.')

    def test_menu_starts_each_single_window_mode_and_can_return_then_quit(self):
        for down_count in (0, 1, 3, 4):
            with self.subTest(down_count=down_count):
                choose = [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN)] * down_count
                choose.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
                back = [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)]
                quit_menu = [pygame.event.Event(pygame.QUIT)]
                with (
                    patch('sys.argv', ['main.py', '--seed', '42', '--radius', '5']),
                    patch('pygame.event.get', side_effect=[choose, back, quit_menu]),
                    patch('src.distrealms.app.show_menu', wraps=app.show_menu) as menu,
                ):
                    app.main()
                self.assertEqual(menu.call_count, 2)
                self.assertFalse(pygame.display.get_init())

    def test_escape_closes_a_shared_child_instead_of_starting_its_own_menu(self):
        world = generate_world(42, 5)
        remote = Mock(world=world, view=Match(world).view_for(0))
        remote.view_for.return_value = remote.view
        events = [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)]
        with (
            patch('sys.argv', ['main.py', '--join']),
            patch('src.distrealms.app.MatchClient', return_value=remote),
            patch('pygame.event.get', return_value=events),
            patch('src.distrealms.app.show_menu') as menu,
        ):
            app.main()
        remote.close.assert_called_once()
        menu.assert_not_called()
        self.assertFalse(pygame.display.get_init())

    def test_restart_replaces_a_paused_bot_match_with_a_fresh_controller(self):
        games = []

        def create_game(world, rules):
            game = SoloMatch(world, rules)
            games.append(game)
            return game

        events = [
            [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)],
            [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r)],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with (
            patch('sys.argv', ['main.py', '--vs-bot', '--seed', '42', '--radius', '5']),
            patch('src.distrealms.app.SoloMatch', side_effect=create_game),
            patch('pygame.event.get', side_effect=events),
        ):
            app.main()
        self.assertEqual(len(games), 2)
        self.assertTrue(games[0].paused)
        self.assertFalse(games[1].paused)
        self.assertIsNot(games[0].bot, games[1].bot)
        self.assertEqual(games[0].state.tick, 0)
        self.assertEqual(games[1].bot.attempted, {})
