from dataclasses import dataclass

from ..world.hex import Hex
from ..world.model import World


@dataclass
class Player:
    id: int
    compute: int = 0
    income_remainder: int = 0


@dataclass
class NodeState:
    owner: int | None = None
    capital_for: int | None = None
    fortified: bool = False


@dataclass
class MatchState:
    world: World
    players: dict[int, Player]
    nodes: dict[Hex, NodeState]
    tick: int = 0
    winner: int | None = None

    @classmethod
    def from_world(cls, world: World) -> "MatchState":
        if not 2 <= len(world.capitals) <= 4:
            raise ValueError("A match needs 2 to 4 capitals")
        capitals = {position: player for player, position in enumerate(world.capitals)}
        players = {player: Player(player) for player in range(len(world.capitals))}
        nodes = {
            position: NodeState(capitals.get(position), capitals.get(position))
            for position, tile in world.tiles.items() if tile.terrain.passable
        }
        if len(capitals) != len(players) or not capitals.keys() <= nodes.keys():
            raise ValueError("Capitals must be distinct traversable nodes")
        return cls(world, players, nodes)
