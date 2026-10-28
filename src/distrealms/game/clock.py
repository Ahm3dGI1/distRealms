from dataclasses import dataclass

TICKS_PER_SECOND = 10
TICK_NS = 1_000_000_000 // TICKS_PER_SECOND


@dataclass
class SimulationClock:
    pending_ns: int = 0

    def advance(self, elapsed_ns: int) -> int:
        """Return full simulation steps, carrying partial steps to the next frame."""
        if type(elapsed_ns) is not int or elapsed_ns < 0:
            raise ValueError("Elapsed time must be a non-negative number of nanoseconds")
        steps, self.pending_ns = divmod(self.pending_ns + elapsed_ns, TICK_NS)
        return steps
