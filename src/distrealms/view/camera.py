from dataclasses import dataclass, field

import pygame

from ..world.hex import Hex

TILE_WIDTH = 120
TILE_HEIGHT = 104
COLUMN_WIDTH = TILE_WIDTH * 0.75


def tile_center(position: Hex) -> pygame.Vector2:
    return pygame.Vector2(COLUMN_WIDTH * position.q, TILE_HEIGHT * (position.r + position.q / 2))


def hex_at(point: pygame.Vector2) -> Hex:
    q = point.x / COLUMN_WIDTH
    r = point.y / TILE_HEIGHT - q / 2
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
        width = COLUMN_WIDTH * 2 * radius + TILE_WIDTH
        height = TILE_HEIGHT * (2 * radius + 1)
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
