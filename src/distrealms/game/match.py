from ..world.model import World
from .clock import SimulationClock, TICKS_PER_SECOND
from .rules import MatchRules
from .state import MatchState


class Match:
    def __init__(self, world: World, rules: MatchRules | None = None):
        self.rules = rules if rules is not None else MatchRules()
        self.state = MatchState.from_world(world)
        self.clock = SimulationClock()
        for player in self.state.players.values():
            player.compute = self.rules.starting_compute

    def income_per_second(self, player_id: int) -> int:
        if player_id not in self.state.players:
            raise ValueError("Unknown player")
        return sum(
            self.rules.capital_income if node.capital_for is not None else self.rules.node_income
            for node in self.state.nodes.values() if node.owner == player_id
        )

    def task_capacity(self, player_id: int) -> int:
        if player_id not in self.state.players:
            raise ValueError("Unknown player")
        return sum(
            self.rules.capital_slots if node.capital_for is not None else self.rules.node_slots
            for node in self.state.nodes.values() if node.owner == player_id
        )

    def spend_compute(self, player_id: int, amount: int) -> bool:
        if player_id not in self.state.players:
            raise ValueError("Unknown player")
        if type(amount) is not int or amount <= 0:
            raise ValueError("Compute cost must be a positive integer")
        player = self.state.players[player_id]
        if player.compute < amount:
            return False
        player.compute -= amount
        return True

    def advance(self, elapsed_ns: int):
        for _ in range(self.clock.advance(elapsed_ns)):
            for player in self.state.players.values():
                earned, player.income_remainder = divmod(
                    player.income_remainder + self.income_per_second(player.id), TICKS_PER_SECOND
                )
                player.compute += earned
            self.state.tick += 1
