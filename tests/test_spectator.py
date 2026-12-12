import os
import unittest
from unittest.mock import patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame

from src.distrealms.game.bot_match import BotMatch
from src.distrealms.view.spectator import SpectatorViewer
from src.distrealms.world.generation import generate_world


class SpectatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((1000, 800))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.world = generate_world(42, 5)
        self.simulation = BotMatch(self.world)
        self.viewer = SpectatorViewer(self.screen, self.world, self.simulation)

    def test_concealed_markers_are_visible_only_in_the_full_map(self):
        target = next(
            p for p, node in self.simulation.match.state.nodes.items() if node.owner is None
        )
        node = self.simulation.match.state.nodes[target]
        node.owner, node.disguised_for = 0, 1
        self.viewer.camera.fit(self.world.radius)
        with patch.object(self.viewer, 'draw_conceal_marker') as marker:
            self.viewer.draw_map_indicators()
        marker.assert_called_once()
        self.assertEqual(marker.call_args.args[1:], (0, 1))
        for player in (0, 1):
            self.viewer.set_perspective(player)
            with patch.object(self.viewer, 'draw_conceal_marker') as marker:
                self.viewer.draw_map_indicators()
            marker.assert_not_called()

    def test_world_and_private_views_switch_without_changing_the_bots(self):
        before = [bot.random.getstate() for bot in self.simulation.bots]
        self.assertIsNone(self.viewer.vision)
        self.assertEqual(len(self.viewer.capitals), 2)
        for player in (0, 1):
            self.viewer.set_perspective(player)
            self.assertEqual(self.viewer.view.player_id, player)
            self.assertEqual(set(self.viewer.capitals), {self.world.capitals[player]})
            self.assertNotIn(self.world.capitals[1 - player], self.viewer.observations)
            self.assertIsNotNone(self.viewer.vision)
        self.viewer.set_perspective(None)
        self.assertEqual(len(self.viewer.capitals), 2)
        self.assertEqual([bot.random.getstate() for bot in self.simulation.bots], before)

    def test_spectator_cannot_submit_gameplay_actions(self):
        self.simulation.advance(5_000_000_000)
        self.viewer.set_perspective(0)
        self.viewer.selected = next(
            p for p, o in self.viewer.observations.items() if o.owner is None
        )
        before = len(self.simulation.match.operations)
        self.assertIsNone(self.viewer.handle_click(self.viewer.capture_button.center))
        self.assertIsNone(self.viewer.node_action_at(self.viewer.fortify_button.center))
        self.assertIsNone(self.viewer.verification_at(self.viewer.verify_button.center))
        self.assertEqual(len(self.simulation.match.operations), before)

    def test_pause_speed_keys_and_buttons_do_not_move_the_map(self):
        self.assertTrue(self.viewer.handle_key(pygame.K_SPACE))
        self.assertTrue(self.simulation.paused)
        self.viewer.handle_click(self.viewer.speed_button.center)
        self.assertEqual(self.simulation.speed, 2)
        self.viewer.handle_key(pygame.K_RIGHTBRACKET)
        self.assertEqual(self.simulation.speed, 4)
        self.viewer.handle_click(self.viewer.watch_buttons[1].center)
        self.assertEqual(self.viewer.perspective, 1)
        self.assertFalse(self.viewer.map_contains(self.viewer.watch_bar.center))

    def test_truth_and_opponent_orders_are_not_drawn_in_a_private_view(self):
        self.simulation.advance(5_000_000_000)
        opponent_target = next(
            p for p, o in self.simulation.view_for(1).observations.items() if o.owner is None
        )
        self.simulation.match.start_capture(1, opponent_target)
        self.viewer.set_perspective(0)
        self.viewer.camera.fit(self.world.radius)
        own = {p for p, o in self.viewer.observations.items() if o.owner == 0}
        self.assertTrue(own)
        with patch.object(self.viewer, 'draw_source_marker') as marker:
            with patch('pygame.draw.line') as line, patch('pygame.draw.arc') as arc:
                self.viewer.draw_map_indicators()
        self.assertEqual({call.args[0] for call in marker.call_args_list}, own)
        line.assert_not_called()
        arc.assert_not_called()
        self.assertEqual(self.viewer.view.operations, ())
        self.assertNotIn(self.world.capitals[1], self.viewer.capitals)

    def test_spectator_controls_fit_all_supported_window_sizes(self):
        for size in ((800, 600), (1280, 800), (1920, 1080)):
            self.viewer.screen = pygame.Surface(size)
            self.viewer.layout()
            self.assertTrue(self.viewer.screen.get_rect().contains(self.viewer.watch_bar))
            self.assertFalse(self.viewer.watch_bar.colliderect(self.viewer.activity_rect))
            for perspective in (None, 0, 1):
                self.viewer.set_perspective(perspective)
                self.viewer.draw(0)
