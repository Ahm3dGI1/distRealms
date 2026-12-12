import os
import unittest
from unittest.mock import patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from src.distrealms import app
from src.distrealms.game.match import Match
from src.distrealms.game.solo import SoloMatch
from src.distrealms.view.camera import tile_center
from src.distrealms.view.player import PlayerViewer


class AppActionTests(unittest.TestCase):
    def attempt_capture(self, paused=False):
        games, viewers, targets = [], [], []
        mode = '--vs-bot' if paused else '--sandbox'
        controller = SoloMatch if paused else Match

        def create_match(world, rules):
            game = controller(world, rules)
            game.advance(4_000_000_000)
            games.append(game)
            return game

        def create_viewer(*args, **kwargs):
            viewer = PlayerViewer(*args, **kwargs)
            viewers.append(viewer)
            return viewer

        def click(point):
            return [
                pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point),
                pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=point),
            ]

        frames = iter(
            ('select', 'pause', 'capture', 'quit') if paused else ('select', 'capture', 'quit')
        )

        def events():
            viewer = viewers[0]
            frame = next(frames)
            if frame == 'select':
                for position, observation in viewer.observations.items():
                    point = tuple(round(v) for v in viewer.camera.to_screen(tile_center(position)))
                    if observation.owner is None and viewer.tile_at(point) == position:
                        targets.append(position)
                        return click(point)
                self.fail('Scenario has no visible neutral tile to select.')
            if frame == 'pause':
                return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)]
            if frame == 'capture':
                return click(viewer.capture_button.center)
            return [pygame.event.Event(pygame.QUIT)]

        ticks = iter(range(0, 1_000_000_000, 100_000_000))
        factory = 'SoloMatch' if paused else 'Match'
        with (
            patch('sys.argv', ['main.py', mode, '--seed', '42', '--radius', '5']),
            patch(f'src.distrealms.app.{factory}', side_effect=create_match),
            patch('src.distrealms.app.PlayerViewer', side_effect=create_viewer),
            patch('pygame.event.get', side_effect=events),
            patch('src.distrealms.app.time.monotonic_ns', side_effect=lambda: next(ticks)),
        ):
            app.main()
        self.assertFalse(pygame.display.get_init())
        return games[0], targets[0]

    def test_map_selection_and_capture_button_submit_one_paid_human_order(self):
        game, target = self.attempt_capture()
        self.assertEqual(len(game.operations), 1)
        operation = game.operations[1]
        self.assertEqual((operation.player_id, operation.target), (0, target))
        self.assertEqual(game.reserved_slots(0), 1)
        self.assertEqual(game.state.players[0].compute, 58 - game.rules.capture_cost)
        self.assertIsNone(operation.completion)

    def test_paused_player_match_rejects_capture_button_input(self):
        game, _ = self.attempt_capture(paused=True)
        self.assertTrue(game.paused)
        self.assertEqual(game.view_for(0).operations, ())
        self.assertEqual(game.reserved_slots(0), 0)
        self.assertEqual(game.state.players[0].compute, 58)
