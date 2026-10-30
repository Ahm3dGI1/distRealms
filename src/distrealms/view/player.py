import pygame

from ..game.clock import TICKS_PER_SECOND
from ..game.reports import PlayerView
from .camera import tile_center
from .theme import EDGE, GREEN, MUTED
from .viewer import WorldViewer


class PlayerViewer(WorldViewer):
    def __init__(self, screen, world, view: PlayerView):
        self.view = view
        super().__init__(screen, world)
        self.focus_home()

    @property
    def subtitle(self):
        return f'Player {self.view.player_id + 1} / Your realm'

    @property
    def observations(self):
        return self.view.observations

    @property
    def capitals(self):
        return {position: observation.capital_for for position, observation in self.observations.items()
                if observation.capital_for is not None}

    def layout(self):
        super().layout()
        self.player_rows = []

    def replace_match(self, world, view: PlayerView):
        self.view = view
        super().replace_world(world)
        self.focus_home()

    def focus_home(self):
        self.selected = self.view.capital
        self.camera.focus(tile_center(self.view.capital), 0.75)

    def draw_summary(self):
        x, width = self.summary_rect.left, self.summary_rect.width
        self.metric(x, 'COMPUTE', str(self.view.compute), f'+{self.view.income}/s')
        self.metric(x + width // 2, 'TASK CAPACITY', str(self.view.task_capacity))

    def selection_status(self):
        observation = self.observations.get(self.selected)
        if not self.world.tiles[self.selected].terrain.passable:
            return 'Impassable terrain'
        if observation is None:
            return 'Owner unknown'
        if observation.owner is None:
            return 'Reported neutral'
        if observation.owner == self.view.player_id:
            return 'Your capital' if self.selected in self.capitals else 'Reported as yours'
        return f'Reported: Player {observation.owner + 1}'

    def selection_notes(self):
        if not self.world.tiles[self.selected].terrain.passable:
            return ['No node on this terrain.', 'Water and highlands cannot be claimed.']
        observation = self.observations.get(self.selected)
        if observation is None:
            return ['No ownership report received.', 'Nearby owned nodes reveal this area.']
        age = (self.view.tick - observation.observed_tick) / TICKS_PER_SECOND
        source = 'your capital' if observation.observer == self.view.capital else f'node {observation.observer.q}, {observation.observer.r}'
        return [f'Observed {age:.1f}s ago by {source}', 'Last reported state; it may have changed.']

    def log_label(self):
        return ('Hide' if self.log_open else 'Show') + ' signal log [L]'

    def draw_activity(self):
        rect = self.activity_rect
        x = rect.left + 18
        self.text('Signal log', x, rect.top + 14, font=self.heading)
        self.text(f'{len(self.observations)} nodes with ownership reports', x, rect.top + 42, MUTED, self.small)
        if not self.view.reports:
            self.text('Listening for the first report...', x, rect.top + 86, MUTED)
            self.text('Nodes send updates every two seconds.', x, rect.top + 112, MUTED, self.small)
            return
        count = min(len(self.view.reports), (rect.height - 76) // 66)
        for index, received in enumerate(reversed(self.view.reports[-count:])):
            origin = received.report.route[0]
            source = 'Capital update' if origin == self.view.capital else f'Node {origin.q}, {origin.r} update'
            age = (self.view.tick - received.received_tick) / TICKS_PER_SECOND
            y = rect.top + 76 + index * 66
            pygame.draw.circle(self.screen, GREEN, (x + 3, y + 8), 3)
            self.text(source, x + 16, y - 2)
            self.text(f'{age:.1f}s ago', rect.right - 76, y, MUTED, self.small)
            self.text(f'{len(received.report.observations)} observations delivered', x + 16, y + 21, MUTED, self.small)
            pygame.draw.line(self.screen, EDGE, (x, y + 49), (rect.right - 18, y + 49))
