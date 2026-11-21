from collections import deque
import heapq
import random

from ..world.hex import Hex
from .reports import Completion, Inspection, Observation, PlayerKnowledge, Report
from .state import MatchState
from .security import ReportSecurity


def routes_to_capital(state: MatchState, player_id: int, exclude: Hex | None = None) -> dict[Hex, tuple[Hex, ...]]:
    capital = state.world.capitals[player_id]
    if capital == exclude or not state.nodes[capital].connected_for(player_id):
        return {}
    routes = {capital: (capital,)}
    queue = deque([capital])
    while queue:
        current = queue.popleft()
        for neighbor in current.neighbors():
            node = state.nodes.get(neighbor)
            if node and neighbor != exclude and node.connected_for(player_id) and neighbor not in routes:
                routes[neighbor] = (neighbor,) + routes[current]
                queue.append(neighbor)
    return routes


class ReportNetwork:
    def __init__(self, state: MatchState, interval_ticks: int, hop_ticks: int, loss_percent: int = 0):
        if min(interval_ticks, hop_ticks) < 1:
            raise ValueError("Report intervals and hop delays must be positive")
        if type(loss_percent) is not int or not 0 <= loss_percent <= 100:
            raise ValueError("Message loss must be an integer from 0 to 100")
        self.state = state
        self.interval_ticks = interval_ticks
        self.hop_ticks = hop_ticks
        self.loss_percent = loss_percent
        self.random = random.Random(state.world.seed ^ 0x10A5)
        self.knowledge = {player: PlayerKnowledge() for player in state.players}
        self.pending: list[tuple[int, int, Report]] = []
        self.sequence = 0
        self.security = ReportSecurity(state.nodes)
        self.invalid_reports = {player: 0 for player in state.players}
        for player, capital in enumerate(state.world.capitals):
            self.knowledge[player].observations[capital] = Observation(player, capital, 0, player)
            self.knowledge[player].source_expected_since[capital] = 0

    def update(self):
        tick = self.state.tick
        while self.pending and self.pending[0][0] <= tick:
            _, _, report = heapq.heappop(self.pending)
            if report.player_id not in self.knowledge:
                continue
            authentication = self.security.accept(report)
            if authentication == 'invalid':
                self.invalid_reports[report.player_id] += 1
            if authentication != 'accepted':
                continue
            if all((node := self.state.nodes.get(position)) is not None and node.connected_for(report.player_id)
                   for position in report.route):
                self.knowledge[report.player_id].receive(report, tick)
        if tick % self.interval_ticks:
            return
        for player in self.state.players:
            for observer, route in routes_to_capital(self.state, player).items():
                self._enqueue(player, observer, route)

    def send_completion(self, player: int, observer: Hex, completion: Completion) -> bool:
        route = routes_to_capital(self.state, player).get(observer)
        if route is None:
            return False
        self._enqueue(player, observer, route, (completion,))
        return True

    def inspection_route(self, player: int, target: Hex):
        routes = routes_to_capital(self.state, player, exclude=target)
        known = self.knowledge[player].observations
        sources = sorted(p for p in target.neighbors() if p in routes
                         and p in known and known[p].owner == player)
        return routes[sources[0]] if sources else None

    def send_inspection(self, player: int, target: Hex, route):
        observer = route[0]
        node = self.state.nodes[target]
        owner = node.owner if self.state.nodes[observer].owner == player else node.reported_owner(player)
        inspection = Inspection(self.sequence + 1, target, observer, owner, self.state.tick)
        self._enqueue(player, observer, route, inspections=(inspection,))

    def _enqueue(self, player, observer, route, completions=(), inspections=()):
        tick = self.state.tick
        observations = () if inspections else tuple(
            (position, Observation(node.reported_owner(player), observer, tick, node.capital_for, node.fortified))
            for position in (observer, *observer.neighbors())
            if (node := self.state.nodes.get(position)) is not None
        )
        self.sequence += 1
        if self.random.randrange(100) < self.loss_percent:
            return
        report = Report(self.sequence, player, route, observations, completions, inspections)
        report = self.security.sign(report)
        delay = self.hop_ticks * max(1, len(route) - 1)
        heapq.heappush(self.pending, (tick + delay, report.id, report))
