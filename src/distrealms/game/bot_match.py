from collections import Counter, deque
from dataclasses import dataclass

from .bot import Bot
from .clock import SimulationClock, TICKS_PER_SECOND, TICK_NS
from .match import Match


@dataclass(frozen=True)
class BotEvent:
    tick: int
    player_id: int
    action: str
    description: str


class BotMatch:
    def __init__(self, world, rules=None):
        if len(world.capitals) != 2:
            raise ValueError('Bot matches need exactly two players.')
        self.match = Match(world, rules)
        self.bots = [Bot(player, world.tiles, world.seed * 2 + player,
                         self.match.rules.node_income, self.match.rules.capital_income) for player in (0, 1)]
        self.clock = SimulationClock()
        self.events = deque(maxlen=8)
        self.counts = Counter()
        self.paused = False
        self.speed = 1

    def view_for(self, player_id):
        return self.match.view_for(player_id)

    def advance(self, elapsed_ns):
        if self.paused or self.match.state.winner is not None:
            return
        for _ in range(self.clock.advance(elapsed_ns * self.speed)):
            tick = self.match.state.tick
            if tick % (3 * TICKS_PER_SECOND) == 0:
                first = (tick // (3 * TICKS_PER_SECOND)) % 2
                for player in (first, 1 - first):
                    bot = self.bots[player]
                    order = bot.decide(self.view_for(player))
                    if order is None:
                        continue
                    try:
                        if order.action == 'verify':
                            self.match.verify_operation(player, order.operation_id)
                        elif order.action == 'capture':
                            self.match.start_capture(player, order.target)
                        else:
                            getattr(self.match, order.action)(player, order.target)
                    except ValueError as error:
                        self.events.append(BotEvent(tick, player, 'rejected', str(error)))
                    else:
                        self.counts[order.action] += 1
                        self.events.append(BotEvent(tick, player, order.action, bot.description))
            self.match.advance(TICK_NS)
            if self.match.state.winner is not None:
                break
