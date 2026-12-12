import heapq
import random
from collections import deque
from dataclasses import dataclass

from ..world.hex import Hex
from .reports import Completion, Inspection, Observation, PlayerKnowledge, Report
from .security import ReportSecurity
from .state import MatchState


@dataclass(frozen=True)
class Transmission:
    player_id: int
    sender: Hex
    receiver: Hex
    reports: tuple[Report, ...]


def routes_to_capital(
    state: MatchState, player_id: int, exclude: Hex | None = None
) -> dict[Hex, tuple[Hex, ...]]:
    capital = state.world.capitals[player_id]
    if capital == exclude or not state.nodes[capital].connected_for(player_id):
        return {}
    routes = {capital: (capital,)}
    queue = deque([capital])
    while queue:
        current = queue.popleft()
        for neighbor in current.neighbors():
            node = state.nodes.get(neighbor)
            if (
                node
                and neighbor != exclude
                and node.connected_for(player_id)
                and neighbor not in routes
            ):
                routes[neighbor] = (neighbor,) + routes[current]
                queue.append(neighbor)
    return routes


class ReportNetwork:
    def __init__(
        self, state: MatchState, interval_ticks: int, hop_ticks: int, loss_percent: int = 0
    ):
        if min(interval_ticks, hop_ticks) < 1:
            raise ValueError('Report intervals and hop delays must be positive')
        if type(loss_percent) is not int or not 0 <= loss_percent <= 100:
            raise ValueError('Message loss must be an integer from 0 to 100')
        self.state = state
        self.interval_ticks = interval_ticks
        self.hop_ticks = hop_ticks
        self.loss_percent = loss_percent
        self.random = random.Random(state.world.seed ^ 0x10A5)
        self.knowledge = {player: PlayerKnowledge() for player in state.players}
        self.pending: list[tuple[int, int, Transmission]] = []
        self.outgoing = {}
        self.transmission_sequence = 0
        self.sequence = 0
        self.security = ReportSecurity(state.nodes)
        self.invalid_reports = {player: 0 for player in state.players}
        for player, capital in enumerate(state.world.capitals):
            self.knowledge[player].observations[capital] = Observation(player, capital, 0, player)
            self.knowledge[player].source_expected_since[capital] = 0

    def update(self):
        tick = self.state.tick
        while self.pending and self.pending[0][0] <= tick:
            _, _, packet = heapq.heappop(self.pending)
            if not all(
                self.state.nodes[p].connected_for(packet.player_id)
                for p in (packet.sender, packet.receiver)
            ):
                continue
            capital = self.state.world.capitals[packet.player_id]
            for report in packet.reports:
                if packet.receiver == capital:
                    self._deliver(report, tick)
                else:
                    self._queue_at(report, packet.receiver)
        if tick % self.interval_ticks == 0:
            for player in self.state.players:
                for observer, route in routes_to_capital(self.state, player).items():
                    self._enqueue(player, observer, route)
        self._flush()

    def _deliver(self, report, tick):
        authentication = self.security.accept(report)
        if authentication == 'invalid':
            self.invalid_reports[report.player_id] += 1
        if authentication == 'accepted':
            self.knowledge[report.player_id].receive(report, tick)

    def _queue_at(self, report, position):
        index = report.route.index(position)
        receiver = report.route[index + 1] if index + 1 < len(report.route) else position
        key = report.player_id, position, receiver
        self.outgoing.setdefault(key, []).append(report)

    def _flush(self):
        outgoing, self.outgoing = self.outgoing, {}
        for (player, sender, receiver), reports in outgoing.items():
            self._transmit(Transmission(player, sender, receiver, tuple(reports)))

    def _transmit(self, packet):
        if self.random.randrange(100) < self.loss_percent:
            return
        self.transmission_sequence += 1
        heapq.heappush(
            self.pending, (self.state.tick + self.hop_ticks, self.transmission_sequence, packet)
        )

    def known_transit_ticks(self, player):
        observations = self.knowledge[player].observations
        capital = self.state.world.capitals[player]
        own = {p for p, observation in observations.items() if observation.owner == player}
        distances = {capital: 0}
        queue = deque([capital])
        while queue:
            position = queue.popleft()
            for neighbor in position.neighbors():
                if neighbor in own and neighbor not in distances:
                    distances[neighbor] = distances[position] + 1
                    queue.append(neighbor)
        return {
            position: self.hop_ticks * max(1, distances.get(position, position.distance(capital)))
            for position in own
        }

    def send_completion(self, player: int, observer: Hex, completion: Completion) -> bool:
        route = routes_to_capital(self.state, player).get(observer)
        if route is None:
            return False
        self._enqueue(player, observer, route, (completion,))
        self._flush()
        return True

    def inspection_route(self, player: int, target: Hex):
        routes = routes_to_capital(self.state, player, exclude=target)
        known = self.knowledge[player].observations
        sources = sorted(
            p for p in target.neighbors() if p in routes and p in known and known[p].owner == player
        )
        return routes[sources[0]] if sources else None

    def send_inspection(self, player: int, target: Hex, route):
        observer = route[0]
        node = self.state.nodes[target]
        owner = (
            node.owner
            if self.state.nodes[observer].owner == player
            else self._observation(player, observer, target).owner
        )
        inspection = Inspection(self.sequence + 1, target, observer, owner, self.state.tick)
        self._enqueue(player, observer, route, inspections=(inspection,))
        self._flush()

    def _enqueue(self, player, observer, route, completions=(), inspections=()):
        observations = (
            ()
            if inspections
            else tuple(
                (position, self._observation(player, observer, position))
                for position in (observer, *observer.neighbors())
                if position in self.state.nodes
            )
        )
        self.sequence += 1
        report = Report(self.sequence, player, route, observations, completions, inspections)
        report = self.security.sign(report)
        self._queue_at(report, observer)

    def _observation(self, player, observer, position):
        source, node = self.state.nodes[observer], self.state.nodes[position]
        hiding = (
            source.disguised_for == player
            and source.reporting_mode == 'hide_expansion'
            and position != observer
            and node.owner == source.owner
        )
        if hiding:
            return Observation(None, observer, self.state.tick)
        return Observation(
            node.reported_owner(player), observer, self.state.tick, node.capital_for, node.fortified
        )
