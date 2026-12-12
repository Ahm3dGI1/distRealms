from collections import deque
from dataclasses import dataclass
from enum import StrEnum

from .hex import Hex


class Terrain(StrEnum):
    GRASS = 'Grassland'
    FOREST = 'Forest'
    HIGHLANDS = 'Highlands'
    WATER = 'Water'

    @property
    def passable(self) -> bool:
        return self in (Terrain.GRASS, Terrain.FOREST)


class Biome(StrEnum):
    TEMPERATE = 'Temperate'
    DESERT = 'Desert'
    ALPINE = 'Alpine'
    WETLAND = 'Wetland'


@dataclass(frozen=True)
class Tile:
    terrain: Terrain
    variant: int = 0
    biome: Biome = Biome.TEMPERATE


@dataclass
class World:
    seed: int
    radius: int
    tiles: dict[Hex, Tile]
    capitals: tuple[Hex, ...]

    def distances_from(self, origin: Hex, limit: int | None = None) -> dict[Hex, int]:
        """Walking distances over land, optionally limited to a local neighborhood."""
        if origin not in self.tiles or not self.tiles[origin].terrain.passable:
            return {}
        distances = {origin: 0}
        queue = deque([origin])
        while queue:
            current = queue.popleft()
            if limit is not None and distances[current] >= limit:
                continue
            for neighbor in current.neighbors():
                tile = self.tiles.get(neighbor)
                if neighbor not in distances and tile and tile.terrain.passable:
                    distances[neighbor] = distances[current] + 1
                    queue.append(neighbor)
        return distances
