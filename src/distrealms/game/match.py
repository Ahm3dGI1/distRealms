import random
from fractions import Fraction

from ..world.hex import Hex
from ..world.model import World
from .clock import TICKS_PER_SECOND, SimulationClock
from .network import ReportNetwork
from .operations import CaptureOperation, OperationView
from .reports import Completion, PlayerView, ReportingView
from .rules import MatchRules
from .state import MatchState


class Match:
    def __init__(self, world: World, rules: MatchRules | None = None):
        self.rules = rules if rules is not None else MatchRules()
        self.state = MatchState.from_world(world)
        self.clock = SimulationClock()
        self.capture_random = random.Random(world.seed ^ 0xF047)
        self.network = ReportNetwork(
            self.state,
            self.rules.report_interval_ticks,
            self.rules.report_hop_ticks,
            self.rules.report_loss_percent,
        )
        self.operations: dict[int, CaptureOperation] = {}
        self.inspection_started = {player: {} for player in self.state.players}
        self.inspection_deadlines = {player: {} for player in self.state.players}
        self.reporting_controls = {player: {} for player in self.state.players}
        for player in self.state.players.values():
            player.compute = self.rules.starting_compute

    def income_per_second(self, player_id: int) -> Fraction:
        if player_id not in self.state.players:
            raise ValueError('Unknown player')
        income = Fraction(0)
        for node in self.state.nodes.values():
            production = (
                self.rules.capital_income
                if node.capital_for is not None
                else self.rules.node_income
            )
            if node.disguised_for is None:
                if node.owner == player_id:
                    income += production
            else:
                stolen = Fraction(production * self.rules.siphon_percent, 100)
                if node.owner == player_id:
                    income += stolen
                if node.disguised_for == player_id:
                    income += production - stolen
        return income

    def task_capacity(self, player_id: int) -> int:
        if player_id not in self.state.players:
            raise ValueError('Unknown player')
        return sum(
            self.rules.capital_slots if node.capital_for is not None else self.rules.node_slots
            for node in self.state.nodes.values()
            if node.capacity_owner == player_id
        )

    def spend_compute(self, player_id: int, amount: int) -> bool:
        if player_id not in self.state.players:
            raise ValueError('Unknown player')
        if type(amount) is not int or amount <= 0:
            raise ValueError('Compute cost must be a positive integer')
        player = self.state.players[player_id]
        if player.compute < amount:
            return False
        player.compute -= amount
        return True

    def view_for(self, player_id: int) -> PlayerView:
        if player_id not in self.state.players:
            raise ValueError('Unknown player')
        knowledge = self.network.knowledge[player_id]
        return PlayerView(
            player_id=player_id,
            capital=self.state.world.capitals[player_id],
            compute=self.state.players[player_id].compute,
            income=float(self.income_per_second(player_id)),
            task_capacity=self.task_capacity(player_id),
            tick=self.state.tick,
            observations=dict(knowledge.observations),
            reports=tuple(knowledge.reports),
            operations=tuple(
                self._operation_view(operation)
                for operation in self.operations.values()
                if operation.player_id == player_id
            ),
            reserved_slots=self.reserved_slots(player_id),
            capture_cost=self.rules.capture_cost,
            capture_ticks=self.rules.capture_ticks,
            capture_slots=self.rules.capture_slots,
            last_received=dict(knowledge.last_received),
            report_timeout_ticks=self.rules.report_timeout_ticks,
            source_expected_since=dict(knowledge.source_expected_since),
            verification_cost=self.rules.verification_cost,
            winner=self.state.winner,
            fortification_cost=self.rules.fortification_cost,
            fortification_failure_percent=self.rules.fortification_failure_percent,
            inspection_cost=self.rules.inspection_cost,
            inspection_timeout_ticks=self.rules.inspection_timeout_ticks,
            inspections=dict(knowledge.inspections),
            inspection_started=dict(self.inspection_started[player_id]),
            rejected_reports=self.network.invalid_reports[player_id],
            report_interval_ticks=self.rules.report_interval_ticks,
            report_hop_ticks=self.rules.report_hop_ticks,
            source_transit_ticks=self.network.known_transit_ticks(player_id),
            inspection_deadlines=dict(self.inspection_deadlines[player_id]),
            reporting={
                position: self._reporting_view(player_id, position, control)
                for position, control in self.reporting_controls[player_id].items()
                if position in knowledge.observations
                and knowledge.observations[position].owner == player_id
            },
        )

    def _reporting_view(self, player, source, control):
        observations = self.network.knowledge[player].observations
        claims = [(source, control.former_owner)]
        for position in source.neighbors():
            observation = observations.get(position)
            if observation is None:
                continue
            claim = observation.owner
            neighbor = self.reporting_controls[player].get(position)
            if control.mode == 'hide_expansion' and claim == player:
                claim = None
            elif neighbor is not None and claim == player:
                claim = neighbor.former_owner
            claims.append((position, claim))
        return ReportingView(control.former_owner, control.mode, tuple(claims))

    def _operation_view(self, operation: CaptureOperation) -> OperationView:
        verification_deadline = operation.verification_deadline_tick
        return OperationView(
            id=operation.id,
            target=operation.target,
            started_tick=operation.started_tick,
            finishes_tick=operation.finishes_tick,
            slots=operation.slots,
            confirmed=operation.confirmed,
            outcome=operation.completion.outcome if operation.confirmed else None,
            timeout_tick=operation.finishes_tick
            + max(
                self.rules.completion_timeout_ticks,
                operation.return_ticks + self.rules.report_interval_ticks,
            ),
            verification_deadline_tick=verification_deadline,
            disguised=operation.disguised,
        )

    def reserved_slots(self, player_id: int) -> int:
        return sum(
            operation.slots
            for operation in self.operations.values()
            if operation.player_id == player_id and not operation.confirmed
        )

    def start_capture(self, player_id: int, target: Hex, disguised: bool = False) -> int:
        self._require_running()
        capacity = self.task_capacity(player_id)
        knowledge = self.network.knowledge[player_id]
        observation = knowledge.observations.get(target)
        inspection = knowledge.inspections.get(target)
        expected_owner = observation.owner if observation is not None else None
        if observation is not None and observation.owner == player_id and inspection is not None:
            expected_owner = inspection.owner
        if target not in self.state.nodes or observation is None or expected_owner == player_id:
            raise ValueError('Choose a reported neutral or enemy node.')
        if type(disguised) is not bool:
            raise ValueError('Invalid concealment option.')
        if disguised and (expected_owner is None or observation.capital_for is not None):
            raise ValueError('Only enemy non-capital nodes can be concealed.')
        sources = sorted(
            position
            for position in target.neighbors()
            if (known := knowledge.observations.get(position)) is not None
            and known.owner == player_id
        )
        if not sources:
            raise ValueError('No adjacent launch node is available.')
        if any(
            operation.player_id == player_id
            and operation.target == target
            and not operation.confirmed
            for operation in self.operations.values()
        ):
            raise ValueError('A capture is already assigned to this node.')
        if capacity - self.reserved_slots(player_id) < self.rules.capture_slots:
            raise ValueError('No free task slots. Wait for a completion report.')
        if not self.spend_compute(player_id, self.rules.capture_cost):
            raise ValueError('Not enough compute.')
        operation_id = len(self.operations) + 1
        self.operations[operation_id] = CaptureOperation(
            operation_id,
            player_id,
            sources[0],
            target,
            self.state.tick,
            self.state.tick + self.rules.capture_ticks,
            self.rules.capture_slots,
            expected_owner=expected_owner,
            disguised=disguised,
            return_ticks=self.network.known_transit_ticks(player_id).get(
                sources[0], self.rules.report_hop_ticks
            )
            + self.rules.report_hop_ticks,
        )
        return operation_id

    def _require_running(self):
        if self.state.winner is not None:
            raise ValueError('The match has ended.')

    def conceal(self, player_id: int, target: Hex) -> int:
        return self.start_capture(player_id, target, disguised=True)

    def set_reporting(self, player_id: int, target: Hex, mode: str):
        self._require_running()
        if mode not in ('cover', 'hide_expansion'):
            raise ValueError('Choose maintain cover or hide expansion.')
        knowledge = self.network.knowledge.get(player_id)
        control = self.reporting_controls.get(player_id, {}).get(target)
        if (
            knowledge is None
            or control is None
            or target not in knowledge.observations
            or knowledge.observations[target].owner != player_id
        ):
            raise ValueError('Choose one of your confirmed concealed footholds.')
        self.reporting_controls[player_id][target] = ReportingView(control.former_owner, mode)
        node = self.state.nodes[target]
        if node.owner == player_id and node.disguised_for == control.former_owner:
            node.reporting_mode = mode

    def maintain_cover(self, player_id: int, target: Hex):
        self.set_reporting(player_id, target, 'cover')

    def hide_expansion(self, player_id: int, target: Hex):
        self.set_reporting(player_id, target, 'hide_expansion')

    def cross_check(self, player_id: int, target: Hex):
        self._require_running()
        self.task_capacity(player_id)
        if target not in self.network.knowledge[player_id].observations:
            raise ValueError('Choose a reported node to cross-check.')
        deadline = self.inspection_deadlines[player_id].get(target)
        if deadline is not None and self.state.tick < deadline:
            raise ValueError('Wait before requesting another cross-check.')
        route = self.network.inspection_route(player_id, target)
        if route is None:
            raise ValueError('No independent neighbor has a route around this node.')
        if not self.spend_compute(player_id, self.rules.inspection_cost):
            raise ValueError('Not enough compute for a cross-check.')
        self.inspection_started[player_id][target] = self.state.tick
        transit = self.network.known_transit_ticks(player_id).get(
            route[0], self.rules.report_hop_ticks
        )
        self.inspection_deadlines[player_id][target] = self.state.tick + max(
            self.rules.inspection_timeout_ticks, transit + self.rules.report_interval_ticks
        )
        self.network.send_inspection(player_id, target, route)

    def fortify(self, player_id: int, target: Hex):
        self._require_running()
        self.task_capacity(player_id)
        observation = self.network.knowledge[player_id].observations.get(target)
        node = self.state.nodes.get(target)
        if observation is None or observation.owner != player_id or node is None:
            raise ValueError('Choose an owned node to fortify.')
        if node.fortified and node.owner == player_id:
            raise ValueError('This node is already fortified.')
        if not self.spend_compute(player_id, self.rules.fortification_cost):
            raise ValueError('Not enough compute.')
        if node.owner == player_id:
            node.fortified = True

    def _advance_captures(self):
        for operation in self.operations.values():
            if operation.completion is not None:
                continue
            if self.state.nodes[operation.source].owner != operation.player_id:
                outcome = 'source_lost'
            elif self.state.tick < operation.finishes_tick:
                continue
            elif self.state.nodes[operation.target].owner != operation.expected_owner:
                outcome = 'unavailable'
            elif (
                self.state.nodes[operation.target].fortified
                and self.capture_random.randrange(100) < self.rules.fortification_failure_percent
            ):
                outcome = 'defended'
            else:
                node = self.state.nodes[operation.target]
                capacity_owner = node.capacity_owner
                node.owner = operation.player_id
                node.disguised_for = operation.expected_owner if operation.disguised else None
                node.concealed_capacity_owner = capacity_owner if operation.disguised else None
                node.reporting_mode = 'cover'
                if not operation.disguised:
                    node.fortified = False
                outcome = 'captured'
            operation.completion = Completion(operation.id, operation.target, outcome)
            observer = operation.target if outcome == 'captured' else operation.source
            self.network.send_completion(operation.player_id, observer, operation.completion)
            if outcome == 'captured' and self.state.nodes[operation.target].capital_for is not None:
                self.state.winner = operation.player_id
                return

    def verify_operation(self, player_id: int, operation_id: int):
        self._require_running()
        operation = self.operations.get(operation_id)
        if (
            player_id not in self.state.players
            or operation is None
            or operation.player_id != player_id
        ):
            raise ValueError('Unknown operation.')
        if operation.confirmed:
            raise ValueError('This operation is already confirmed.')
        if not self._operation_view(operation).overdue(self.state.tick):
            raise ValueError('Wait until the completion report is overdue.')
        started = operation.verification_started_tick
        if started is not None and self.state.tick < operation.verification_deadline_tick:
            raise ValueError('A status check is already in progress.')
        if not self.spend_compute(player_id, self.rules.verification_cost):
            raise ValueError('Not enough compute for a status check.')
        operation.verification_started_tick = self.state.tick
        transit = self.network.known_transit_ticks(player_id).get(
            operation.source, operation.return_ticks
        )
        operation.verification_deadline_tick = self.state.tick + max(
            self.rules.verification_timeout_ticks, transit + self.rules.report_interval_ticks
        )
        if operation.completion is not None:
            self.network.send_completion(player_id, operation.source, operation.completion)

    def _confirm_captures(self):
        for operation in self.operations.values():
            if operation.confirmed:
                continue
            received = self.network.knowledge[operation.player_id].completions.get(operation.id)
            if received is not None and received == operation.completion:
                operation.confirmed = True
                if received.outcome == 'captured':
                    if operation.disguised:
                        self.reporting_controls[operation.player_id][operation.target] = (
                            ReportingView(operation.expected_owner)
                        )
                    else:
                        self.reporting_controls[operation.player_id].pop(operation.target, None)
                knowledge = self.network.knowledge[operation.player_id]
                inspection = knowledge.inspections.get(operation.target)
                if (
                    received.outcome == 'captured'
                    and inspection is not None
                    and operation.started_tick >= inspection.observed_tick
                ):
                    knowledge.inspections.pop(operation.target)
                    self.inspection_started[operation.player_id].pop(operation.target, None)
                    self.inspection_deadlines[operation.player_id].pop(operation.target, None)

    def advance(self, elapsed_ns: int):
        if self.state.winner is not None:
            return
        for _ in range(self.clock.advance(elapsed_ns)):
            for player in self.state.players.values():
                earned, player.income_remainder = divmod(
                    player.income_remainder + self.income_per_second(player.id), TICKS_PER_SECOND
                )
                player.compute += earned
            self.state.tick += 1
            self._advance_captures()
            self.network.update()
            self._confirm_captures()
            if self.state.winner is not None:
                break
