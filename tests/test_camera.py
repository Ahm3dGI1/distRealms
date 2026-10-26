import unittest

import pygame

from src.distrealms.view.camera import Camera, hex_at, tile_center
from src.distrealms.world.hex import Hex


class CameraTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
