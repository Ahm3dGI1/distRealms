import unittest

import pygame

from src.distrealms.view.camera import Camera, TILE_HEIGHT, TILE_WIDTH, hex_at, tile_center
from src.distrealms.world.hex import Hex


class CameraTests(unittest.TestCase):
    def test_flat_hex_placement_and_picking_agree_near_all_six_edges(self):
        origin = tile_center(Hex(0, 0))
        for neighbor in Hex(0, 0).neighbors():
            direction = tile_center(neighbor) - origin
            self.assertEqual(hex_at(origin + direction * 0.45), Hex(0, 0))
            self.assertEqual(hex_at(origin + direction * 0.55), neighbor)
        self.assertEqual(tile_center(Hex(0, 1)), pygame.Vector2(0, TILE_HEIGHT))
        self.assertEqual(tile_center(Hex(1, 0)), pygame.Vector2(TILE_WIDTH * 0.75, TILE_HEIGHT / 2))

    def test_pick_tiles_after_panning_and_zooming(self):
        camera = Camera(pygame.Rect(0, 78, 1142, 774))
        camera.fit(9)
        camera.pan((120, -85))
        camera.zoom_at((450, 350), 1.8)
        for position in (Hex(0, 0), Hex(-9, 3), Hex(5, -7), Hex(9, 0)):
            with self.subTest(position=position):
                point = camera.to_screen(tile_center(position))
                self.assertEqual(hex_at(camera.to_world(point)), position)

    def test_zoom_stays_anchored_to_mouse(self):
        camera = Camera(pygame.Rect(0, 78, 1142, 774))
        point = (240, 390)
        before = camera.to_world(point)
        camera.zoom_at(point, 1.4)
        self.assertLess(camera.to_world(point).distance_to(before), 0.0001)

    def test_fit_keeps_world_extremes_in_view(self):
        camera = Camera(pygame.Rect(0, 78, 1142, 774))
        camera.fit(9)
        for position in (Hex(9, 0), Hex(-9, 0), Hex(0, 9), Hex(0, -9)):
            self.assertTrue(camera.viewport.collidepoint(camera.to_screen(tile_center(position))))

    def test_resizing_refits_a_fitted_map(self):
        camera = Camera(pygame.Rect(0, 78, 1142, 774))
        camera.fit(9)
        previous_zoom = camera.zoom
        camera.resize(pygame.Rect(16, 88, 480, 440), 9)
        self.assertLess(camera.zoom, previous_zoom)
        for position in (Hex(9, 0), Hex(-9, 0), Hex(0, 9), Hex(0, -9)):
            self.assertTrue(camera.viewport.collidepoint(camera.to_screen(tile_center(position))))

    def test_resizing_preserves_a_manual_focus(self):
        camera = Camera(pygame.Rect(0, 78, 1142, 774))
        camera.fit(9)
        camera.focus(tile_center(Hex(4, -2)), 0.7)
        camera.resize(pygame.Rect(16, 88, 480, 440), 9)
        self.assertEqual(camera.center, tile_center(Hex(4, -2)))
        self.assertEqual(camera.zoom, 0.7)

    def test_zoom_out_after_fitting_a_large_world_does_not_zoom_in(self):
        camera = Camera(pygame.Rect(16, 88, 488, 440))
        camera.fit(20)
        previous_zoom = camera.zoom
        camera.zoom_at(camera.viewport.center, 1 / 1.15)
        self.assertLess(camera.zoom, previous_zoom)


if __name__ == "__main__":
    unittest.main()
