"""Seeded terrain regions and randomized, reachable starting positions."""

import math
import random

from .hex import Hex, hexagon
from .model import Biome, Terrain, Tile, World


DEFAULT_RADIUS = 9
MIN_RADIUS = 5
MAX_RADIUS = 20


class GenerationError(RuntimeError):
    pass


class Noise:
    """A small interpolated random field; enough for broad terrain regions."""

    def __init__(self, rng: random.Random):
        self.values = {(x, y): rng.random() for x in range(-12, 13) for y in range(-12, 13)}

    def sample(self, x: float, y: float) -> float:
        left, top = math.floor(x), math.floor(y)
        fx, fy = x - left, y - top
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a = self.values[left, top] * (1 - fx) + self.values[left + 1, top] * fx
        b = self.values[left, top + 1] * (1 - fx) + self.values[left + 1, top + 1] * fx
        return a * (1 - fy) + b * fy


def make_terrain(seed: int, radius: int, rng: random.Random) -> World:
    elevation, moisture = Noise(rng), Noise(rng)
    positions = hexagon(radius)
    heights = {
        position: (
            0.75 * elevation.sample(position.q / 4, position.r / 4)
            + 0.25 * elevation.sample(position.q / 2 + 0.7, position.r / 2 + 0.7)
        )
        for position in positions
    }
    ordered = sorted(heights.values())
    waterline = ordered[int(len(ordered) * 0.18)]
    highlands = ordered[int(len(ordered) * 0.90)]
    tiles = {}
    for position in positions:
        height = heights[position]
        if height < waterline:
            terrain = Terrain.WATER
        elif height >= highlands:
            terrain = Terrain.HIGHLANDS
        elif moisture.sample(position.q / 3 + 0.3, position.r / 3 + 0.3) > 0.53:
            terrain = Terrain.FOREST
        else:
            terrain = Terrain.GRASS
        tiles[position] = Tile(terrain, rng.randrange(256))

    world = World(seed, radius, tiles, ())
    # Keep one landmass: inaccessible little islands make unusable starting sites.
    remaining = {position for position, tile in tiles.items() if tile.terrain.passable}
    components = []
    while remaining:
        component = set(world.distances_from(min(remaining)))
        components.append(component)
        remaining.difference_update(component)
    mainland = max(components, key=len)
    for component in components:
        if component is not mainland:
            for position in component:
                tiles[position] = Tile(Terrain.WATER, tiles[position].variant)
    assign_biomes(world)
    return world


def assign_biomes(world: World):
    rng = random.Random(world.seed ^ 0xB10)
    temperature, rainfall = Noise(rng), Noise(rng)
    land = [position for position, tile in world.tiles.items() if tile.terrain != Terrain.WATER]
    land.sort(key=lambda position: temperature.sample(position.q / 5, position.r / 5))
    band = len(land) // 5
    cold, dry = set(land[:band]), set(land[-band:])
    middle = [position for position in land if position not in cold and position not in dry]
    middle.sort(key=lambda position: rainfall.sample(position.q / 4, position.r / 4))
    wet = set(middle[-band:])
    for position in land:
        tile = world.tiles[position]
        biome = (Biome.ALPINE if position in cold else Biome.DESERT if position in dry
                 else Biome.WETLAND if position in wet else Biome.TEMPERATE)
        terrain = Terrain.GRASS if biome == Biome.DESERT and tile.terrain == Terrain.FOREST else tile.terrain
        world.tiles[position] = Tile(terrain, tile.variant, biome)


def choose_capitals(world: World, players: int, rng: random.Random) -> tuple[Hex, ...] | None:
    # Compare land reachable in two steps, rather than geometric distance over water.
    space = {
        position: len(world.distances_from(position, limit=2)) - 1
        for position, tile in world.tiles.items()
        if tile.terrain.passable
    }
    candidates = [
        position for position, available in space.items()
        if available >= 10
        and sum(
            neighbor in space for neighbor in position.neighbors()
        ) >= 4
    ]
    rng.shuffle(candidates)
    distances = {}
    for first in candidates[:80]:
        chosen = [first]
        for candidate in candidates:
            if candidate in chosen:
                continue
            if max(space[p] for p in (*chosen, candidate)) - min(space[p] for p in (*chosen, candidate)) > 3:
                continue
            suitable = True
            for capital in chosen:
                if capital not in distances:
                    distances[capital] = world.distances_from(capital)
                if distances[capital].get(candidate, 0) < world.radius:
                    suitable = False
                    break
            if suitable:
                chosen.append(candidate)
            if len(chosen) == players:
                rng.shuffle(chosen)
                return tuple(chosen)
    return None


def generate_world(seed: int, radius: int = DEFAULT_RADIUS, players: int = 2) -> World:
    if not MIN_RADIUS <= radius <= MAX_RADIUS:
        raise ValueError(f"Radius must be between {MIN_RADIUS} and {MAX_RADIUS}")
    if not 2 <= players <= 4:
        raise ValueError("World previews support 2 to 4 players")
    rng = random.Random(seed)
    for _ in range(24):
        world = make_terrain(seed, radius, rng)
        passable = sum(tile.terrain.passable for tile in world.tiles.values())
        if passable < len(world.tiles) * 0.55:
            continue
        capitals = choose_capitals(world, players, rng)
        if capitals is not None:
            world.capitals = capitals
            for capital in capitals:
                tile = world.tiles[capital]
                world.tiles[capital] = Tile(Terrain.GRASS, tile.variant, tile.biome)
            return world
    raise GenerationError("Could not find suitable starting positions; try another seed or a larger world")
