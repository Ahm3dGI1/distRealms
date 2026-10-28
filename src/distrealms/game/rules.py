from dataclasses import dataclass


@dataclass(frozen=True)
class MatchRules:
    starting_compute: int = 50
    node_income: int = 1
    capital_income: int = 2
    node_slots: int = 1
    capital_slots: int = 2

    def __post_init__(self):
        values = (self.starting_compute, self.node_income, self.capital_income,
                  self.node_slots, self.capital_slots)
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError("Match rules must be non-negative integers")
        if self.capital_income == 0 or self.node_slots == 0 or self.capital_slots == 0:
            raise ValueError("Capital income and task capacities must be positive")
