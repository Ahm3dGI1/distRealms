from dataclasses import dataclass

from ..world.hex import Hex
from .reports import Completion


@dataclass
class CaptureOperation:
    id: int
    player_id: int
    source: Hex
    target: Hex
    started_tick: int
    finishes_tick: int
    slots: int
    completion: Completion | None = None
    confirmed: bool = False


@dataclass(frozen=True)
class OperationView:
    id: int
    target: Hex
    started_tick: int
    finishes_tick: int
    slots: int
    confirmed: bool
    outcome: str | None
    timeout_tick: int

    def overdue(self, tick: int) -> bool:
        return not self.confirmed and tick >= self.timeout_tick
