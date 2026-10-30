import math
from pathlib import Path

import pygame

from ..game.reports import Observation
from ..world.hex import Hex
from ..world.model import Terrain, World
from .camera import Camera, TILE_HEIGHT, TILE_WIDTH, tile_center
from .theme import DARK, GOLD, PAPER, WATER, font

ART_DIRECTORY = Path(__file__).resolve().parents[3] / 'assets' / 'kenney' / 'hexagon-pack'
PLAYER_COLORS = ((227, 177, 79), (112, 173, 211), (192, 119, 139), (166, 149, 200))
SPRITES = {
    Terrain.GRASS: ('grass',),
    Terrain.FOREST: ('forest', 'forest_sparse', 'forest'),
    Terrain.HIGHLANDS: ('highlands', 'highlands_scattered'),
}
EDGES = ((1, 2), (0, 1), (5, 0), (4, 5), (3, 4), (2, 3))


class TerrainRenderer:
    def __init__(self):
        self.originals = {}
        for name in ('grass', 'forest', 'forest_sparse', 'highlands', 'highlands_scattered', 'castle'):
            sprite = pygame.image.load(ART_DIRECTORY / f'{name}.png').convert_alpha()
            if name != 'castle':
                sprite.fill((132, 188, 140, 255), special_flags=pygame.BLEND_RGBA_MULT)
                sprite.fill((63, 11, 25, 0), special_flags=pygame.BLEND_RGBA_ADD)
                unconfirmed = pygame.transform.grayscale(sprite)
                unconfirmed.set_alpha(170)
                subdued = sprite.copy()
                subdued.blit(unconfirmed, (0, 0))
                subdued.fill((190, 208, 188, 255), special_flags=pygame.BLEND_RGBA_MULT)
                subdued.fill((30, 36, 30, 0), special_flags=pygame.BLEND_RGBA_ADD)
                self.originals[name + '-unknown'] = subdued
            self.originals[name] = sprite
        self.scaled: dict[tuple[str, int], pygame.Surface] = {}
        self.land_colors = {
            False: self.originals['grass'].get_at((60, 20)),
            True: self.originals['grass-unknown'].get_at((60, 20)),
        }
        self.label_font = font(12, bold=True)

    def sprite(self, name: str, height: int) -> pygame.Surface:
        key = name, height
        if key not in self.scaled:
            if len(self.scaled) > 240:
                self.scaled.clear()
            original = self.originals[name]
            width = max(1, round(original.get_width() * height / original.get_height()))
            self.scaled[key] = pygame.transform.smoothscale(original, (width, height))
        return self.scaled[key]

    @staticmethod
    def polygon(center, zoom: float):
        x, y = center
        w, h = TILE_WIDTH * zoom / 2, TILE_HEIGHT * zoom / 2
        return [(round(px), round(py)) for px, py in (
            (x, y - h), (x + w, y - h / 2), (x + w, y + h / 2),
            (x, y + h), (x - w, y + h / 2), (x - w, y - h / 2),
        )]

    def draw(self, screen, world: World, camera: Camera, selected: Hex | None,
             hovered: Hex | None, grid: bool, seconds: float,
             capitals: dict[Hex, int], observations: dict[Hex, Observation] | None = None):
        screen.set_clip(camera.viewport)
        screen.fill(PAPER, camera.viewport)
        height = max(1, round(TILE_HEIGHT * camera.zoom))
        visible = []
        for position in sorted(world.tiles, key=lambda p: (p.r, p.q)):
            point = camera.to_screen(tile_center(position))
            if camera.viewport.inflate(height * 2, height * 2).collidepoint(point):
                visible.append((position, point))
                pygame.draw.polygon(screen, (185, 192, 174), self.polygon(point + (2, 4), camera.zoom))
        for position, point in visible:
            tile = world.tiles[position]
            unknown = observations is not None and position not in observations
            base = WATER if tile.terrain == Terrain.WATER else self.land_colors[unknown]
            pygame.draw.polygon(screen, base, self.polygon(point, camera.zoom))
        for position, point in visible:
            tile = world.tiles[position]
            if tile.terrain == Terrain.WATER:
                self.draw_water(screen, point, camera.zoom, seconds, tile.variant)
            else:
                names = SPRITES[tile.terrain]
                name = names[tile.variant % len(names)]
                if observations is not None and position not in observations:
                    name += '-unknown'
                sprite = self.sprite(name, height)
                screen.blit(sprite, sprite.get_rect(center=(round(point.x), round(point.y))))
            if grid:
                pygame.draw.aalines(screen, (126, 151, 117), True, self.polygon(point, camera.zoom))
        self.draw_coasts(screen, world, visible, camera.zoom)
        if observations is not None:
            for position, point in visible:
                observation = observations.get(position)
                if observation is not None and observation.owner is not None:
                    pygame.draw.polygon(screen, PLAYER_COLORS[observation.owner],
                                        self.polygon(point, camera.zoom), 2)
        for capital, index in capitals.items():
            point = camera.to_screen(tile_center(capital))
            castle = self.sprite('castle', max(26, round(110 * camera.zoom)))
            screen.blit(castle, castle.get_rect(midbottom=(round(point.x), round(point.y + height * 0.18))))
            self.capital_marker(screen, point, height, index)
        if hovered is not None and hovered != selected:
            pygame.draw.aalines(screen, (248, 245, 220), True,
                               self.polygon(camera.to_screen(tile_center(hovered)), camera.zoom))
        if selected is not None:
            corners = self.polygon(camera.to_screen(tile_center(selected)), camera.zoom)
            pygame.draw.polygon(screen, DARK, corners, 5)
            pygame.draw.polygon(screen, GOLD, corners, 3)
        screen.set_clip(None)

    def draw_coasts(self, screen, world, visible, zoom):
        for position, point in visible:
            if world.tiles[position].terrain != Terrain.WATER:
                continue
            corners = self.polygon(point, zoom)
            for neighbor, (a, b) in zip(position.neighbors(), EDGES):
                tile = world.tiles.get(neighbor)
                if tile and tile.terrain != Terrain.WATER:
                    pygame.draw.line(screen, (218, 218, 183), corners[a], corners[b], max(1, round(3 * zoom)))

    @staticmethod
    def draw_water(screen, point, zoom, seconds, variant):
        if zoom < 0.28:
            return
        drift = math.sin(seconds * 0.8 + variant) * 3 * zoom
        for dx, dy in ((-14, -8), (9, 17)):
            x, y = point.x + dx * zoom + drift, point.y + dy * zoom
            pygame.draw.line(screen, (147, 187, 188), (x - 9 * zoom, y), (x + 9 * zoom, y), 1)

    def capital_marker(self, screen, point, height, index):
        text = self.label_font.render(f'P{index + 1}', True, DARK)
        rect = text.get_rect(midbottom=(round(point.x), round(point.y - max(22, height * 0.62))))
        background = rect.inflate(12, 6)
        pygame.draw.rect(screen, DARK, background.move(0, 2), border_radius=4)
        pygame.draw.rect(screen, PLAYER_COLORS[index], background, border_radius=4)
        screen.blit(text, rect)
