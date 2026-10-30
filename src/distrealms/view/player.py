import pygame

from ..game.clock import TICKS_PER_SECOND
from ..game.reports import PlayerView
from .camera import tile_center
from .theme import GREEN, MUTED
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
        return {
            position: observation.capital_for
            for position, observation in self.observations.items()
            if observation.capital_for is not None
        }

    def layout(self):
        super().layout()
        self.player_rows = []
        self.details_rect.top = self.summary_rect.bottom + 12
        self.details_rect.height = 232 if self.screen.get_height() < 760 else 260
        self.activity_rect.top = self.details_rect.bottom + 12
        self.activity_rect.height = self.new_button.top - self.activity_rect.top - 12

    def replace_match(self, world, view: PlayerView):
        self.view = view
        super().replace_world(world)
        self.focus_home()

    def focus_home(self):
        self.selected = self.view.capital
        self.camera.focus(tile_center(self.view.capital), 0.75)

    def draw_summary(self):
        rect = self.summary_rect
        self.text('YOUR NETWORK', rect.left + 16, rect.top + 12, MUTED, self.small)
        self.text(str(self.view.compute), rect.left + 16, rect.top + 33, font=self.number)
        value_width = self.number.size(str(self.view.compute))[0]
        self.text('compute', rect.left + value_width + 24, rect.top + 49, MUTED, self.small)
        self.text(f'+{self.view.income}/s', rect.right - 72, rect.top + 41, GREEN, self.heading)
        self.text(f'{self.view.task_capacity} total slots', rect.left + 16, rect.top + 79, MUTED, self.small)
        count = len(self.observations)
        known = f'{count} known node' + ('s' if count != 1 else '')
        self.text(known, rect.right - self.small.size(known)[0] - 16, rect.top + 79, MUTED, self.small)

    def selection_status(self):
        tile = self.world.tiles[self.selected]
        observation = self.observations.get(self.selected)
        if not tile.terrain.passable:
            return 'Impassable terrain'
        if observation is None:
            return 'Owner unknown'
        if observation.owner is None:
            return 'Neutral / reported'
        if observation.owner == self.view.player_id:
            return 'Your capital' if self.selected in self.capitals else 'Your province'
        return f'Player {observation.owner + 1} / reported'

    def selection_rows(self):
        tile = self.world.tiles[self.selected]
        rows = [('Terrain', tile.terrain.value)]
        if not tile.terrain.passable:
            return rows
        observation = self.observations.get(self.selected)
        if observation is None:
            return rows + [('Information', 'Not observed')]
        observer = observation.observer
        source = 'Capital' if observer == self.view.capital else f'{observer.q}, {observer.r}'
        age = (self.view.tick - observation.observed_tick) / TICKS_PER_SECOND
        return rows + [('Reported by', source), ('Observation age', f'{age:.1f}s')]

    def draw_activity(self):
        rect = self.activity_rect
        self.text('Incoming reports', rect.left + 16, rect.top + 12, font=self.heading)
        if not self.view.reports:
            self.text('Waiting for the first report...', rect.left + 16, rect.top + 46, MUTED, self.small)
            return
        count = min(3, max(0, (rect.height - 38) // 36))
        for index, received in enumerate(reversed(self.view.reports[-count:] if count else ())):
            origin = received.report.route[0]
            age = (self.view.tick - received.received_tick) / TICKS_PER_SECOND
            source = 'Capital' if origin == self.view.capital else f'Node {origin.q}, {origin.r}'
            y = rect.top + 42 + index * 36
            pygame.draw.circle(self.screen, GREEN, (rect.left + 20, y + 7), 3)
            self.text(source, rect.left + 32, y - 3)
            time = f'{age:.1f}s ago'
            self.text(time, rect.right - 16 - self.small.size(time)[0], y, MUTED, self.small)
            self.text(f'{len(received.report.observations)} node observations', rect.left + 32, y + 16, MUTED, self.small)
