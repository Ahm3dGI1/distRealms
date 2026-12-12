from dataclasses import dataclass
from fractions import Fraction

from ..world.hex import Hex
from ..world.model import World


@dataclass
class Player:
    id: int
    compute: int = 0
    income_remainder: Fraction = Fraction(0)


@dataclass
class NodeState:
    owner: int | None = None
    capital_for: int | None = None
    fortified: bool = False
    disguised_for: int | None = None
    reporting_mode: str = 'cover'
    concealed_capacity_owner: int | None = None

    def connected_for(self, player_id: int) -> bool:
        return self.owner == player_id or self.disguised_for == player_id

    def reported_owner(self, player_id: int) -> int | None:
        if self.disguised_for is not None and self.owner != player_id:
            return self.disguised_for
        return self.owner

    @property
    def capacity_owner(self):
        if self.disguised_for is None:
            return self.owner
        return (
            self.disguised_for
            if self.concealed_capacity_owner is None
            else self.concealed_capacity_owner
        )


@dataclass
class MatchState:
    world: World
    players: dict[int, Player]
    nodes: dict[Hex, NodeState]
    tick: int = 0
    winner: int | None = None

    @classmethod
    def from_world(cls, world: World) -> 'MatchState':
        if not 2 <= len(world.capitals) <= 4:
            raise ValueError('A match needs 2 to 4 capitals')
        capitals = {position: player for player, position in enumerate(world.capitals)}
        players = {player: Player(player) for player in range(len(world.capitals))}
        nodes = {
            position: NodeState(capitals.get(position), capitals.get(position))
            for position, tile in world.tiles.items()
            if tile.terrain.passable
        }
        if len(capitals) != len(players) or not capitals.keys() <= nodes.keys():
            raise ValueError('Capitals must be distinct traversable nodes')
        return cls(world, players, nodes)
