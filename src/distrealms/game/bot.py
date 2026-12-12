import random
from collections import deque
from dataclasses import dataclass
from fractions import Fraction

from ..world.hex import Hex
from .reports import PlayerView


@dataclass(frozen=True)
class BotOrder:
    action: str
    target: Hex | None = None
    operation_id: int | None = None


def apply_order(match, player_id, order):
    if order.action == 'verify':
        match.verify_operation(player_id, order.operation_id)
    elif order.action == 'capture':
        match.start_capture(player_id, order.target)
    else:
        getattr(match, order.action)(player_id, order.target)


class Bot:
    def __init__(
        self,
        player_id,
        tiles,
        seed,
        node_income=Fraction(1, 4),
        capital_income=2,
        siphon_percent=50,
    ):
        self.player_id = player_id
        self.land = {p for p, tile in tiles.items() if tile.terrain.passable}
        self.random = random.Random(seed)
        self.node_income = node_income
        self.capital_income = capital_income
        self.siphon_percent = siphon_percent
        self.goal = None
        self.attempted = {}
        self.inspected = {}
        self.last_inspection = -1000
        self.last_recovery = -1000
        self.description = 'Waiting for frontier reports'

    def _distances(self, start, allowed):
        distances = {start: 0}
        queue = deque([start])
        while queue:
            position = queue.popleft()
            for neighbor in position.neighbors():
                if neighbor in allowed and neighbor not in distances:
                    distances[neighbor] = distances[position] + 1
                    queue.append(neighbor)
        return distances

    def decide(self, view: PlayerView):
        if view.player_id != self.player_id:
            raise ValueError("Bot received another player's view.")
        if view.winner is not None:
            self.description = 'Match finished'
            return None
        own = {
            p for p, observation in view.observations.items() if observation.owner == self.player_id
        }
        enemies = {
            p
            for p, observation in view.observations.items()
            if observation.owner is not None and observation.owner != self.player_id
        }
        pending = {operation.target for operation in view.operations if not operation.confirmed}
        overdue = [
            op
            for op in view.operations
            if op.overdue(view.tick) and not op.verification_pending(view.tick)
        ]
        if (
            overdue
            and view.compute >= view.verification_cost
            and (view.task_capacity <= view.reserved_slots or view.tick - self.last_recovery >= 90)
        ):
            self.last_recovery = view.tick
            self.description = 'Recovering a missing task result'
            return BotOrder('verify', operation_id=overdue[0].id)
        free = view.task_capacity - view.reserved_slots
        candidates = [
            p
            for p, observation in view.observations.items()
            if p in self.land
            and p not in pending
            and any(neighbor in own for neighbor in p.neighbors())
            and (
                observation.owner != self.player_id
                or (p in view.inspections and view.inspections[p].owner != self.player_id)
            )
            and view.tick - self.attempted.get(p, -1000) >= 60
        ]
        capitals = [p for p in enemies if view.observations[p].capital_for is not None]
        reclaim = [p for p in candidates if p in own]
        immediate = [p for p in candidates if p in capitals] or reclaim
        if immediate and free > 0 and view.compute >= view.capture_cost:
            return self._capture(min(immediate), view, concealed=False)
        for source, control in view.reporting.items():
            if control.mode == 'cover':
                self.description = 'Hiding nearby expansion through a concealed node'
                return BotOrder('hide_expansion', source)
        if (
            view.capital in own
            and not view.observations[view.capital].fortified
            and view.compute >= view.fortification_cost + view.capture_cost
            and (view.tick >= 300 or any(p.distance(view.capital) <= 3 for p in enemies))
            and view.tick - self.attempted.get(view.capital, -1000) >= 80
        ):
            self.attempted[view.capital] = view.tick
            self.description = 'Fortifying the capital'
            return BotOrder('fortify', view.capital)
        expected_income = 0
        for position in own:
            production = self.capital_income if position == view.capital else self.node_income
            if position in view.reporting:
                production *= Fraction(self.siphon_percent, 100)
            expected_income += production
        if (
            view.income < float(expected_income)
            and view.compute >= view.inspection_cost + view.capture_cost
            and view.tick - self.last_inspection >= 80
        ):
            suspects = sorted(
                own, key=lambda p: (min((p.distance(e) for e in enemies), default=0), p)
            )
            for target in suspects:
                if view.tick - self.inspected.get(target, -1000) < 160:
                    continue
                routes = (
                    self._distances(view.capital, own - {target}) if target != view.capital else {}
                )
                if not any(neighbor in routes for neighbor in target.neighbors()):
                    continue
                self.inspected[target] = view.tick
                self.last_inspection = view.tick
                self.description = f'Cross-checking income loss near {target.q}, {target.r}'
                return BotOrder('cross_check', target)
        if not candidates or free <= 0 or view.compute < view.capture_cost:
            self.description = 'Waiting for compute or confirmations'
            return None
        if capitals:
            self.goal = min(capitals, key=lambda p: p.distance(view.capital))
        else:
            self.goal = None
        distances = self._distances(self.goal, self.land) if self.goal is not None else {}
        variation = {p: self.random.uniform(0, 3) for p in sorted(candidates)}

        def score(position):
            unknown = sum(
                neighbor in self.land and neighbor not in view.observations
                for neighbor in position.neighbors()
            )
            direction = (
                distances.get(position, 1000) * 4
                if capitals
                else position.distance(view.capital) * 0.15
            )
            return (
                direction - unknown * 3 - variation[position] - (2 if position in enemies else 0),
                position,
            )

        target = min(candidates, key=score)
        if not capitals:
            self.goal = target
        concealed = (
            target in enemies
            and view.observations[target].capital_for is None
            and view.income >= self.capital_income + 3 * self.node_income
            and self.random.random() < 0.3
        )
        return self._capture(target, view, concealed)

    def _capture(self, target, view, concealed):
        self.attempted[target] = view.tick
        reclaim = view.observations[target].owner == self.player_id
        self.description = (
            'Reclaiming a suspect node'
            if reclaim
            else 'Establishing a concealed foothold'
            if concealed
            else 'Attacking the enemy capital'
            if view.observations[target].capital_for is not None
            else 'Taking an enemy node'
            if view.observations[target].owner is not None
            else 'Expanding toward unexplored territory'
        )
        return BotOrder('conceal' if concealed else 'capture', target)
