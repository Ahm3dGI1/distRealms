from dataclasses import dataclass, field

import pygame

from ..world.hex import Hex

TILE_WIDTH = 120
TILE_HEIGHT = 140
ROW_HEIGHT = 105


def tile_center(position: Hex) -> pygame.Vector2:
    return pygame.Vector2(TILE_WIDTH * (position.q + position.r / 2), ROW_HEIGHT * position.r)


def hex_at(point: pygame.Vector2) -> Hex:
    r = point.y / ROW_HEIGHT
    q = point.x / TILE_WIDTH - r / 2
    s = -q - r
    iq, ir, cube_s = round(q), round(r), round(s)
    if abs(iq - q) > abs(ir - r) and abs(iq - q) > abs(cube_s - s):
        iq = -ir - cube_s
    elif abs(ir - r) > abs(cube_s - s):
        ir = -iq - cube_s
    return Hex(iq, ir)


@dataclass
class Camera:
    viewport: pygame.Rect
    zoom: float = 1.0
    center: pygame.Vector2 = field(default_factory=pygame.Vector2)
    fitted: bool = False

    def to_screen(self, point: pygame.Vector2) -> pygame.Vector2:
        return (point - self.center) * self.zoom + self.viewport.center

    def to_world(self, point) -> pygame.Vector2:
        return (pygame.Vector2(point) - self.viewport.center) / self.zoom + self.center

    def fit(self, radius: int):
        width = TILE_WIDTH * (2 * radius + 1)
        height = ROW_HEIGHT * 2 * radius + TILE_HEIGHT
        self.zoom = min((self.viewport.width - 72) / width, (self.viewport.height - 72) / height)
        self.center.update(0, 0)
        self.fitted = True

    def resize(self, viewport: pygame.Rect, radius: int):
        self.viewport = viewport
        if self.fitted:
            self.fit(radius)

    def focus(self, point, zoom: float):
        self.center = pygame.Vector2(point)
        self.zoom = zoom
        self.fitted = False

    def zoom_at(self, point, factor: float):
        before = self.to_world(point)
        self.zoom = max(0.04, min(1.8, self.zoom * factor))
        self.center += before - self.to_world(point)
        self.fitted = False

    def pan(self, delta):
        self.center -= pygame.Vector2(delta) / self.zoom
        self.fitted = False
