from pathlib import Path

import pygame

from ..game.reports import Observation
from ..world.hex import Hex
from ..world.model import Biome, Terrain, Tile, World
from .camera import TILE_HEIGHT, TILE_WIDTH, Camera, tile_center
from .theme import DARK, PAPER, font

ART_DIRECTORY = Path(__file__).resolve().parents[3] / 'assets' / 'world-map'
PLAYER_COLORS = ((211, 78, 74), (112, 173, 211), (192, 119, 139), (166, 149, 200))
GROUND_COLORS = {
    Biome.TEMPERATE: (139, 147, 105),
    Biome.DESERT: (222, 205, 163),
    Biome.ALPINE: (173, 189, 197),
    Biome.WETLAND: (123, 137, 109),
}
SOURCE_HEX_WIDTH = 240  # Ground width inside the pack's padded 466x405 canvas.
ROAD_DIRECTIONS = ('SE', 'NE', 'N', 'NW', 'SW', 'S')


def variants(*prefixes):
    return tuple(
        path.stem for prefix in prefixes for path in sorted(ART_DIRECTORY.glob(prefix + '*.png'))
    )


GRASS_SPRITES = {
    Biome.TEMPERATE: variants('Hex - Plains (lush)', 'Hex - Hills (lush)'),
    Biome.DESERT: variants('Hex - Plains (desert)', 'Hex - Hills (desert)', 'Hex - Ruin (desert)'),
    Biome.ALPINE: variants('Hex - Snow (field)', 'Hex - Snow (drifts)', 'Hex - Hills (snowy)'),
    Biome.WETLAND: variants('Hex - Plains (damp)', 'Hex - Wetlands'),
}
FOREST_SPRITES = {
    Biome.TEMPERATE: variants(
        'Hex - Forest, conifer (lush)',
        'Hex - Forest, deciduous',
        'Hex - Forest, mixed',
        'Hex - Sparse Trees (lush)',
    ),
    Biome.DESERT: GRASS_SPRITES[Biome.DESERT],
    Biome.ALPINE: variants('Hex - Forest, conifer (snowy)', 'Hex - Sparse Trees (snowy)'),
    Biome.WETLAND: variants('Hex - Wetlands'),
}
MOUNTAIN_SPRITES = {
    biome: variants(
        *(
            f'Hex - Mountains, {height} ({surface})'
            for height in ('foothills', 'low', 'medium', 'peak')
        )
    )
    for biome, surface in (
        (Biome.TEMPERATE, 'lush'),
        (Biome.DESERT, 'rocky'),
        (Biome.ALPINE, 'snowy'),
        (Biome.WETLAND, 'lush'),
    )
}
WATER_SPRITES = variants('Hex - Water - Ocean')


def reported_connections(observations):
    connections = {}
    for position, observation in (observations or {}).items():
        if observation.owner is None:
            continue
        directions = tuple(
            index
            for index, neighbor in enumerate(position.neighbors())
            if neighbor in observations and observations[neighbor].owner == observation.owner
        )
        if directions:
            connections[position] = directions
    return connections


class TerrainRenderer:
    def __init__(self):
        self.originals = {}
        self.scaled = {}
        self.label_font = font(12, bold=True)

    def original(self, name):
        if name not in self.originals:
            if name.endswith('-unknown'):
                original = self.original(name.removesuffix('-unknown'))
                sprite = original.copy()
                muted = pygame.transform.grayscale(original)
                muted.set_alpha(55)
                sprite.blit(muted, (0, 0))
            elif name.startswith('road-'):
                direction = name.removeprefix('road-')
                piece = {'NW': 'NE', 'SW': 'SE'}.get(direction, direction)
                sprite = self.original(f'Hex - Dirt Path 1 {piece}').copy()
                sprite.fill((40, 30, 10, 0), special_flags=pygame.BLEND_RGBA_ADD)
                if direction in ('NW', 'SW'):
                    sprite = pygame.transform.flip(sprite, True, False)
            else:
                filename = {
                    'castle': 'Buildings - City with Wall (blue)',
                    'castle-red': 'Buildings - City with Wall (red)',
                }.get(name, name)
                sprite = pygame.image.load(ART_DIRECTORY / f'{filename}.png').convert_alpha()
            self.originals[name] = sprite
        return self.originals[name]

    def sprite(self, name: str, height: int) -> pygame.Surface:
        key = name, height, 'icon'
        if key not in self.scaled:
            original = self.original(name)
            cropped = original.subsurface(original.get_bounding_rect())
            width = max(1, round(cropped.get_width() * height / cropped.get_height()))
            self.scaled[key] = pygame.transform.smoothscale(cropped, (width, height))
        return self.scaled[key]

    def tile_sprite(self, name, zoom):
        original = self.original(name)
        scale = TILE_WIDTH * zoom / SOURCE_HEX_WIDTH
        size = tuple(max(1, round(dimension * scale)) for dimension in original.get_size())
        key = name, size, 'tile'
        if key not in self.scaled:
            if len(self.scaled) > 400:
                self.scaled.clear()
            self.scaled[key] = pygame.transform.smoothscale(original, size)
        return self.scaled[key]

    @staticmethod
    def tile_name(tile: Tile):
        if tile.terrain == Terrain.WATER:
            names = WATER_SPRITES
        else:
            names = {
                Terrain.GRASS: GRASS_SPRITES,
                Terrain.FOREST: FOREST_SPRITES,
                Terrain.HIGHLANDS: MOUNTAIN_SPRITES,
            }[tile.terrain][tile.biome]
        return names[tile.variant % len(names)]

    @staticmethod
    def capital_name(player):
        return 'castle' if player % 2 else 'castle-red'

    @staticmethod
    def polygon(center, zoom: float):
        x, y = center
        w, h = TILE_WIDTH * zoom / 2, TILE_HEIGHT * zoom / 2
        return [
            (round(px), round(py))
            for px, py in (
                (x - w / 2, y - h),
                (x + w / 2, y - h),
                (x + w, y),
                (x + w / 2, y + h),
                (x - w / 2, y + h),
                (x - w, y),
            )
        ]

    def draw(
        self,
        screen,
        world: World,
        camera: Camera,
        selected: Hex | None,
        hovered: Hex | None,
        grid: bool,
        seconds: float,
        capitals: dict[Hex, int],
        observations: dict[Hex, Observation] | None = None,
        vision: set[Hex] | None = None,
    ):
        screen.set_clip(camera.viewport)
        screen.fill(PAPER, camera.viewport)
        visible = [(position, camera.to_screen(tile_center(position))) for position in world.tiles]
        margin = round(TILE_HEIGHT * camera.zoom * 2)
        visible = [
            (position, point)
            for position, point in visible
            if camera.viewport.inflate(margin, margin).collidepoint(point)
        ]
        visible.sort(key=lambda item: (item[1].y, item[1].x))
        for position, point in visible:
            tile = world.tiles[position]
            color = (98, 142, 164) if tile.terrain == Terrain.WATER else GROUND_COLORS[tile.biome]
            pygame.draw.polygon(screen, color, self.polygon(point, camera.zoom))
        for position, point in visible:
            name = self.tile_name(world.tiles[position])
            if observations is not None and position not in observations:
                name += '-unknown'
            sprite = self.tile_sprite(name, camera.zoom)
            screen.blit(sprite, sprite.get_rect(center=(round(point.x), round(point.y))))
            if grid:
                pygame.draw.aalines(screen, (126, 134, 114), True, self.polygon(point, camera.zoom))
        self.draw_connections(screen, visible, camera, observations)
        if observations is not None:
            for position, point in visible:
                observation = observations.get(position)
                if observation is not None and observation.owner is not None:
                    pygame.draw.polygon(
                        screen,
                        PLAYER_COLORS[observation.owner],
                        self.polygon(point, camera.zoom),
                        2,
                    )
        for capital, index in capitals.items():
            point = camera.to_screen(tile_center(capital))
            castle = self.sprite(self.capital_name(index), max(24, round(72 * camera.zoom)))
            screen.blit(
                castle,
                castle.get_rect(midbottom=(round(point.x), round(point.y + 16 * camera.zoom))),
            )
            self.capital_marker(screen, point, TILE_HEIGHT * camera.zoom, index)
        if vision is not None:
            self.draw_fog(screen, visible, camera, vision, observations or {})
        if hovered is not None and hovered != selected:
            pygame.draw.aalines(
                screen,
                (248, 245, 220),
                True,
                self.polygon(camera.to_screen(tile_center(hovered)), camera.zoom),
            )
        if selected is not None:
            corners = self.polygon(camera.to_screen(tile_center(selected)), camera.zoom)
            pygame.draw.polygon(screen, DARK, corners, 5)
            pygame.draw.polygon(screen, (255, 255, 255), corners, 3)
        screen.set_clip(None)

    def draw_fog(self, screen, visible, camera, vision, observations):
        overlay = pygame.Surface(camera.viewport.size, pygame.SRCALPHA)
        for position, point in visible:
            if position not in vision:
                alpha = 130 if position in observations else 205
                center = point - pygame.Vector2(camera.viewport.topleft)
                pygame.draw.polygon(overlay, (14, 24, 31, alpha), self.polygon(center, camera.zoom))
        screen.blit(overlay, camera.viewport.topleft)

    def draw_connections(self, screen, visible, camera, observations):
        connections = reported_connections(observations)
        for position, point in visible:
            for direction in connections.get(position, ()):
                sprite = self.tile_sprite(f'road-{ROAD_DIRECTIONS[direction]}', camera.zoom)
                screen.blit(sprite, sprite.get_rect(center=(round(point.x), round(point.y))))

    def capital_marker(self, screen, point, height, index):
        text = self.label_font.render(f'P{index + 1}', True, DARK)
        rect = text.get_rect(
            midbottom=(round(point.x + height * 0.3), round(point.y - height * 0.22))
        )
        background = rect.inflate(12, 6)
        pygame.draw.rect(screen, DARK, background.move(0, 2), border_radius=4)
        pygame.draw.rect(screen, PLAYER_COLORS[index], background, border_radius=4)
        screen.blit(text, rect)
