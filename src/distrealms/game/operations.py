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
    verification_started_tick: int | None = None
    expected_owner: int | None = None
    disguised: bool = False
    return_ticks: int = 0
    verification_deadline_tick: int | None = None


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
    verification_deadline_tick: int | None = None
    disguised: bool = False

    def overdue(self, tick: int) -> bool:
        return not self.confirmed and tick >= self.timeout_tick

    def verification_pending(self, tick: int) -> bool:
        return (
            not self.confirmed
            and self.verification_deadline_tick is not None
            and tick < self.verification_deadline_tick
        )
