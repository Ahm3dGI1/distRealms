import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from src.distrealms.game.match import Match
from src.distrealms.view.player import PlayerViewer
from src.distrealms.world.hex import Hex
from src.distrealms.world.model import Terrain, Tile, World


class PlayerUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((1000, 820))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.world = World(7, 4, {Hex(q, 0): Tile(Terrain.GRASS) for q in range(5)},
                           (Hex(0, 0), Hex(4, 0)))
        self.match = Match(self.world)
        self.viewer = PlayerViewer(self.screen, self.world, self.match.view_for(0))

    def test_hidden_capital_is_not_drawn_or_listed(self):
        self.assertEqual(self.viewer.player_rows, [])
        with patch.object(self.viewer.art, "capital_marker") as marker:
            self.viewer.draw(0)
        self.assertEqual(marker.call_count, 1)
        self.assertEqual(marker.call_args.args[-1], 0)

    def test_selecting_an_unknown_enemy_capital_does_not_reveal_its_owner(self):
        self.viewer.selected = Hex(4, 0)
        with patch.object(self.viewer, "text") as text:
            self.viewer.draw_sidebar()
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn("Owner unknown", labels)
        self.assertFalse(any("Player 2" in label for label in labels))

    def test_resource_labels_use_the_latest_player_view(self):
        self.match.advance(5_000_000_000)
        self.viewer.view = self.match.view_for(0)
        with patch.object(self.viewer, "text") as text:
            self.viewer.draw_sidebar()
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn("Compute: 60", labels)
        self.assertIn("Income: +2/s", labels)
        self.assertNotIn("Waiting for the first report...", labels)


if __name__ == "__main__":
    unittest.main()
