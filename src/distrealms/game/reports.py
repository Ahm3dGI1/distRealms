from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ..world.hex import Hex

if TYPE_CHECKING:
    from .operations import OperationView


@dataclass(frozen=True)
class Observation:
    owner: int | None
    observer: Hex
    observed_tick: int
    capital_for: int | None = None
    fortified: bool = False


@dataclass(frozen=True)
class Completion:
    operation_id: int
    target: Hex
    outcome: str


@dataclass(frozen=True)
class Inspection:
    id: int
    target: Hex
    observer: Hex
    owner: int | None
    observed_tick: int


@dataclass(frozen=True)
class Report:
    id: int
    player_id: int
    route: tuple[Hex, ...]
    observations: tuple[tuple[Hex, Observation], ...]
    completions: tuple[Completion, ...] = ()
    inspections: tuple[Inspection, ...] = ()
    signature: str = field(default='', compare=False, repr=False)


@dataclass(frozen=True)
class ReceivedReport:
    report: Report
    received_tick: int


@dataclass(frozen=True)
class ReportingView:
    former_owner: int
    mode: str = 'cover'
    claims: tuple[tuple[Hex, int | None], ...] = ()


@dataclass(frozen=True)
class PlayerView:
    player_id: int
    capital: Hex
    compute: int
    income: float
    task_capacity: int
    tick: int
    observations: dict[Hex, Observation]
    reports: tuple[ReceivedReport, ...]
    operations: tuple['OperationView', ...] = ()
    reserved_slots: int = 0
    capture_cost: int = 40
    capture_ticks: int = 40
    capture_slots: int = 1
    last_received: dict[Hex, int] = field(default_factory=dict)
    report_timeout_ticks: int = 80
    source_expected_since: dict[Hex, int] = field(default_factory=dict)
    verification_cost: int = 5
    winner: int | None = None
    fortification_cost: int = 30
    fortification_failure_percent: int = 30
    inspection_cost: int = 10
    inspection_timeout_ticks: int = 80
    inspections: dict[Hex, Inspection] = field(default_factory=dict)
    inspection_started: dict[Hex, int] = field(default_factory=dict)
    rejected_reports: int = 0
    report_interval_ticks: int = 20
    report_hop_ticks: int = 20
    source_transit_ticks: dict[Hex, int] = field(default_factory=dict)
    inspection_deadlines: dict[Hex, int] = field(default_factory=dict)
    reporting: dict[Hex, ReportingView] = field(default_factory=dict)

    def source_overdue(self, position: Hex) -> bool:
        since = self.last_received.get(position, self.source_expected_since.get(position))
        timeout = self.report_timeout_ticks
        if position not in self.last_received:
            timeout = max(
                timeout, self.source_transit_ticks.get(position, 0) + self.report_interval_ticks
            )
        return since is not None and self.tick - since >= timeout


@dataclass
class PlayerKnowledge:
    observations: dict[Hex, Observation] = field(default_factory=dict)
    reports: list[ReceivedReport] = field(default_factory=list)
    seen_reports: set[int] = field(default_factory=set)
    completions: dict[int, Completion] = field(default_factory=dict)
    last_received: dict[Hex, int] = field(default_factory=dict)
    source_expected_since: dict[Hex, int] = field(default_factory=dict)
    inspections: dict[Hex, Inspection] = field(default_factory=dict)

    def receive(self, report: Report, tick: int):
        if report.id in self.seen_reports:
            return
        self.seen_reports.add(report.id)
        self.last_received[report.route[0]] = tick
        for completion in report.completions:
            self.completions.setdefault(completion.operation_id, completion)
        for inspection in report.inspections:
            previous = self.inspections.get(inspection.target)
            if previous is None or inspection.id > previous.id:
                self.inspections[inspection.target] = inspection
        for position, observation in report.observations:
            previous = self.observations.get(position)
            if previous is None or observation.observed_tick >= previous.observed_tick:
                self.observations[position] = observation
                if observation.owner == report.player_id:
                    self.source_expected_since.setdefault(position, tick)
                else:
                    self.source_expected_since.pop(position, None)
        self.reports.append(ReceivedReport(report, tick))
        self.reports = self.reports[-8:]
