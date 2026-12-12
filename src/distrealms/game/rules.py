from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class MatchRules:
    starting_compute: int = 50
    node_income: int | Fraction = Fraction(1, 4)
    capital_income: int = 2
    node_slots: int = 1
    capital_slots: int = 2
    report_interval_ticks: int = 20
    report_hop_ticks: int = 20
    capture_cost: int = 40
    capture_ticks: int = 40
    capture_slots: int = 1
    report_timeout_ticks: int = 80
    report_loss_percent: int = 10
    completion_timeout_ticks: int = 80
    verification_cost: int = 5
    verification_timeout_ticks: int = 80
    fortification_cost: int = 30
    fortification_failure_percent: int = 30
    siphon_percent: int = 50
    inspection_cost: int = 10
    inspection_timeout_ticks: int = 80

    def __post_init__(self):
        values = (
            self.starting_compute,
            self.capital_income,
            self.node_slots,
            self.capital_slots,
            self.report_interval_ticks,
            self.report_hop_ticks,
            self.capture_cost,
            self.capture_ticks,
            self.capture_slots,
            self.report_timeout_ticks,
            self.completion_timeout_ticks,
            self.verification_cost,
            self.verification_timeout_ticks,
            self.fortification_cost,
            self.inspection_cost,
            self.inspection_timeout_ticks,
        )
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError('Match rules must be non-negative integers')
        if type(self.node_income) not in (int, Fraction) or self.node_income < 0:
            raise ValueError('Node income must be a non-negative integer or Fraction')
        if self.capital_income == 0 or self.node_slots == 0 or self.capital_slots == 0:
            raise ValueError('Capital income and task capacities must be positive')
        if self.report_interval_ticks == 0 or self.report_hop_ticks == 0:
            raise ValueError('Report intervals and hop delays must be positive')
        if min(self.capture_cost, self.capture_ticks, self.capture_slots) == 0:
            raise ValueError('Capture cost, duration, and required slots must be positive')
        if self.report_timeout_ticks <= self.report_interval_ticks:
            raise ValueError('Report timeout must allow at least one report interval')
        if type(self.report_loss_percent) is not int or not 0 <= self.report_loss_percent <= 100:
            raise ValueError('Message loss must be an integer from 0 to 100')
        if self.completion_timeout_ticks == 0:
            raise ValueError('Completion timeout must be positive')
        if self.verification_cost == 0 or self.verification_timeout_ticks == 0:
            raise ValueError('Verification cost and timeout must be positive')
        if self.fortification_cost == 0:
            raise ValueError('Fortification cost must be positive')
        if (
            type(self.fortification_failure_percent) is not int
            or not 0 <= self.fortification_failure_percent <= 100
        ):
            raise ValueError('Fortification failure chance must be an integer from 0 to 100')
        if type(self.siphon_percent) is not int or not 1 <= self.siphon_percent <= 99:
            raise ValueError('Siphoning must leave both players a share of production')
        if min(self.inspection_cost, self.inspection_timeout_ticks) == 0:
            raise ValueError('Inspection cost and timeout must be positive')
