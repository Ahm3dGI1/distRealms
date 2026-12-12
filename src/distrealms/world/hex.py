from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class Hex:
    q: int
    r: int

    def neighbors(self) -> tuple['Hex', ...]:
        return tuple(
            Hex(self.q + dq, self.r + dr)
            for dq, dr in (
                (1, 0),
                (1, -1),
                (0, -1),
                (-1, 0),
                (-1, 1),
                (0, 1),
            )
        )

    def distance(self, other: 'Hex') -> int:
        dq, dr = self.q - other.q, self.r - other.r
        return max(abs(dq), abs(dr), abs(dq + dr))


def hexagon(radius: int) -> tuple[Hex, ...]:
    return tuple(
        Hex(q, r)
        for q in range(-radius, radius + 1)
        for r in range(max(-radius, -q - radius), min(radius, -q + radius) + 1)
    )
