import os
import unittest
from dataclasses import replace

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame

from src.distrealms.game.match import Match
from src.distrealms.game.reports import Observation
from src.distrealms.view.camera import tile_center
from src.distrealms.view.player import PlayerViewer
from src.distrealms.view.viewer import WorldViewer
from src.distrealms.world.hex import Hex, hexagon
from src.distrealms.world.model import Terrain, Tile, World


class FogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((1000, 800))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.world = World(
            7, 3, {p: Tile(Terrain.GRASS) for p in hexagon(3)}, (Hex(-2, 0), Hex(2, 0))
        )
        self.match = Match(self.world)
        self.viewer = PlayerViewer(self.screen, self.world, self.match.view_for(0))
        self.viewer.camera.fit(3)

    def test_initial_vision_only_covers_reported_capital_and_neighbors(self):
        capital = self.world.capitals[0]
        self.assertEqual(
            self.viewer.vision, {capital, *capital.neighbors()} & self.world.tiles.keys()
        )
        self.assertNotIn(self.world.capitals[1], self.viewer.capitals)

    def test_actual_hidden_ownership_cannot_change_vision(self):
        before = self.viewer.vision
        self.match.state.nodes[Hex(1, 0)].owner = 0
        self.assertEqual(self.viewer.vision, before)

    def test_vision_recedes_on_reported_loss_without_erasing_memory(self):
        target = Hex(0, 0)
        observations = dict(self.viewer.observations)
        observations[target] = Observation(0, target, 10)
        self.viewer.view = replace(self.viewer.view, observations=observations)
        self.assertIn(Hex(1, 0), self.viewer.vision)
        observations[target] = Observation(1, target, 20)
        self.assertNotIn(Hex(1, 0), self.viewer.vision)
        self.assertIn(target, self.viewer.observations)

    def test_fog_darkens_unseen_tiles_more_than_remembered_tiles(self):
        renderer, camera = self.viewer.art, self.viewer.camera
        target = Hex(1, 0)
        point = camera.to_screen(tile_center(target))
        pixel = round(point.x), round(point.y)
        colors = []
        for observations, vision in (
            ({}, {target}),
            ({target: Observation(1, target, 0)}, set()),
            ({}, set()),
        ):
            surface = pygame.Surface(self.screen.get_size())
            surface.fill((200, 200, 200))
            renderer.draw_fog(surface, [(target, point)], camera, vision, observations)
            colors.append(sum(surface.get_at(pixel)[:3]))
        self.assertGreater(colors[0], colors[1])
        self.assertGreater(colors[1], colors[2])

    def test_preview_has_no_fog(self):
        self.assertIsNone(WorldViewer(self.screen, self.world).vision)
