from .bot import Bot
from .clock import SimulationClock, TICKS_PER_SECOND, TICK_NS
from .match import Match


class SoloMatch(Match):
    def __init__(self, world, rules=None):
        if len(world.capitals) != 2:
            raise ValueError('Player-versus-bot matches need exactly two players.')
        super().__init__(world, rules)
        self.bot = Bot(1, world.tiles, world.seed * 2 + 1,
                       self.rules.node_income, self.rules.capital_income)
        self.frame_clock = SimulationClock()
        self.paused = False

    def advance(self, elapsed_ns):
        if self.paused or self.state.winner is not None:
            return
        for _ in range(self.frame_clock.advance(elapsed_ns)):
            if self.state.tick % (3 * TICKS_PER_SECOND) == 0:
                order = self.bot.decide(self.view_for(1))
                if order is not None:
                    try:
                        if order.action == 'verify':
                            self.verify_operation(1, order.operation_id)
                        elif order.action == 'capture':
                            self.start_capture(1, order.target)
                        else:
                            getattr(self, order.action)(1, order.target)
                    except ValueError:
                        pass
            super().advance(TICK_NS)
            if self.state.winner is not None:
                break
