import math
from pathlib import Path

import pygame

from ..game.reports import Observation
from ..world.hex import Hex
from ..world.model import Terrain, World
from .camera import Camera, TILE_HEIGHT, TILE_WIDTH, tile_center

ART_DIRECTORY = Path(__file__).resolve().parents[3] / "assets" / "kenney" / "hexagon-pack"
PLAYER_COLORS = ((234, 177, 76), (124, 182, 226), (207, 126, 155), (196, 187, 231))
SPRITES = {
    Terrain.GRASS: ("grass",),
    Terrain.FOREST: ("forest", "forest_sparse", "forest"),
    Terrain.HIGHLANDS: ("highlands", "highlands_scattered"),
}


class TerrainRenderer:
    def __init__(self):
        self.originals = {
            name: pygame.image.load(ART_DIRECTORY / f"{name}.png").convert_alpha()
            for name in ("grass", "forest", "forest_sparse", "highlands", "highlands_scattered", "castle")
        }
        self.scaled: dict[tuple[str, int], pygame.Surface] = {}
        shade = pygame.Surface((TILE_WIDTH, TILE_HEIGHT), pygame.SRCALPHA)
        pygame.draw.polygon(shade, (12, 31, 34, 155), self.polygon((60, 70), 1))
        self.originals["unknown"] = shade
        self.label_font = pygame.font.SysFont("segoeui", 13, bold=True)

    def sprite(self, name: str, height: int) -> pygame.Surface:
        key = name, height
        if key not in self.scaled:
            if len(self.scaled) > 180:
                self.scaled.clear()
            original = self.originals[name]
            width = max(1, round(original.get_width() * height / original.get_height()))
            self.scaled[key] = pygame.transform.smoothscale(original, (width, height))
        return self.scaled[key]

    @staticmethod
    def polygon(center, zoom: float):
        x, y = center
        w, h = TILE_WIDTH * zoom / 2, TILE_HEIGHT * zoom / 2
        return [(x, y - h), (x + w, y - h / 2), (x + w, y + h / 2),
                (x, y + h), (x - w, y + h / 2), (x - w, y - h / 2)]

    def draw(self, screen, world: World, camera: Camera, selected: Hex | None,
             hovered: Hex | None, grid: bool, seconds: float,
             capitals: dict[Hex, int], observations: dict[Hex, Observation] | None = None):
        screen.set_clip(camera.viewport)
        screen.fill((23, 48, 52), camera.viewport)
        height = max(1, round(TILE_HEIGHT * camera.zoom))
        positions = sorted(world.tiles, key=lambda position: (position.r, position.q))
        visible = []
        for position in positions:
            point = camera.to_screen(tile_center(position))
            if not camera.viewport.inflate(height * 2, height * 2).collidepoint(point):
                continue
            visible.append((position, point))
            if world.tiles[position].terrain == Terrain.WATER:
                pygame.draw.polygon(screen, (46, 102, 113), self.polygon(point, camera.zoom))
                self.draw_water(screen, point, camera.zoom, seconds, world.tiles[position].variant)
        for position, point in visible:
            tile = world.tiles[position]
            if tile.terrain != Terrain.WATER:
                names = SPRITES[tile.terrain]
                sprite = self.sprite(names[tile.variant % len(names)], height)
                screen.blit(sprite, sprite.get_rect(center=(round(point.x), round(point.y))))
                if observations is not None:
                    observation = observations.get(position)
                    if observation is None:
                        shade = self.sprite("unknown", height)
                        screen.blit(shade, shade.get_rect(center=(round(point.x), round(point.y))))
                    elif observation.owner is not None:
                        pygame.draw.polygon(screen, PLAYER_COLORS[observation.owner],
                                            self.polygon(point, camera.zoom), 2)
            if grid:
                pygame.draw.polygon(screen, (45, 109, 79), self.polygon(point, camera.zoom), 1)
        for capital, index in capitals.items():
            point = camera.to_screen(tile_center(capital))
            castle = self.sprite("castle", max(18, round(100 * camera.zoom)))
            screen.blit(castle, castle.get_rect(midbottom=(round(point.x), round(point.y + height * 0.22))))
            self.capital_marker(screen, point, height, index)
        if hovered is not None and hovered != selected:
            pygame.draw.polygon(screen, (205, 217, 176), self.polygon(
                camera.to_screen(tile_center(hovered)), camera.zoom), 1)
        if selected is not None:
            pygame.draw.polygon(screen, (255, 225, 153), self.polygon(
                camera.to_screen(tile_center(selected)), camera.zoom), 3)
        screen.set_clip(None)

    @staticmethod
    def draw_water(screen, point, zoom, seconds, variant):
        # Small moving wave marks keep the preview alive without changing the map.
        drift = math.sin(seconds * 1.2 + variant) * 2
        for dx, dy in ((-14, -8), (9, 17)):
            x, y = point.x + dx * zoom + drift, point.y + dy * zoom
            pygame.draw.line(screen, (77, 135, 143), (x - 9 * zoom, y), (x + 9 * zoom, y), 1)

    def capital_marker(self, screen, point, height, index):
        text = self.label_font.render(f"P{index + 1}", True, (35, 40, 38))
        rect = text.get_rect(midbottom=(round(point.x), round(point.y - height * 0.40)))
        background = rect.inflate(14, 6)
        pygame.draw.rect(screen, PLAYER_COLORS[index], background, border_radius=4)
        screen.blit(text, rect)
