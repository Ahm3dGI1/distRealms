import pygame

from ..game.clock import TICKS_PER_SECOND
from ..game.reports import PlayerView
from .camera import tile_center
from .viewer import INK, MUTED, PAPER, WorldViewer


class PlayerViewer(WorldViewer):
    def __init__(self, screen, world, view: PlayerView):
        self.view = view
        super().__init__(screen, world)
        self.focus_home()

    @property
    def subtitle(self):
        return f"Player {self.view.player_id + 1} / Reports"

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
        self.home_button = pygame.Rect(self.sidebar.x + 32, 648, 234, 36)

    def replace_match(self, world, view: PlayerView):
        self.view = view
        super().replace_world(world)
        self.focus_home()

    def focus_home(self):
        self.selected = self.view.capital
        self.camera.center = tile_center(self.view.capital)
        self.camera.zoom = max(0.7, self.camera.zoom)

    def draw_sidebar(self):
        pygame.draw.rect(self.screen, PAPER, self.sidebar)
        x = self.sidebar.x + 25
        self.text(f"Player {self.view.player_id + 1}", x, 106, font=self.heading)
        self.text(f"Compute: {self.view.compute}", x, 145, font=self.heading)
        self.text(f"Income: +{self.view.income}/s", x, 180)
        self.text(f"Total task slots: {self.view.task_capacity}", x, 210, MUTED, self.small)
        pygame.draw.line(self.screen, (208, 211, 192), (x, 242), (self.sidebar.right - 25, 242))
        if self.selected is not None:
            tile = self.world.tiles[self.selected]
            observation = self.observations.get(self.selected)
            self.text(tile.terrain.value, x, 260, font=self.heading)
            self.text(f"Hex {self.selected.q}, {self.selected.r}", x, 294, MUTED)
            if not tile.terrain.passable:
                self.text("Impassable terrain", x, 330)
            elif observation is None:
                self.text("Owner unknown", x, 330)
                self.text("No observation received.", x, 362, MUTED, self.small)
            else:
                owner = "Neutral" if observation.owner is None else f"Player {observation.owner + 1}"
                self.text(f"Reported owner: {owner}", x, 330)
                observer = observation.observer
                self.text(f"Observed from {observer.q}, {observer.r}", x, 362, MUTED, self.small)
                age = (self.view.tick - observation.observed_tick) / TICKS_PER_SECOND
                self.text(f"Observation age: {age:.1f}s", x, 389, MUTED, self.small)
        else:
            self.text("Your known map", x, 260, font=self.heading)
            self.text("Select a tile to inspect its reports.", x, 300, MUTED, self.small)
        pygame.draw.line(self.screen, (208, 211, 192), (x, 427), (self.sidebar.right - 25, 427))
        self.text("Recent reports", x, 446, font=self.heading)
        if self.notice:
            self.text(self.notice, x, 482, (148, 68, 52), self.small)
        elif not self.view.reports:
            self.text("Waiting for the first report...", x, 482, MUTED, self.small)
        for index, received in enumerate(reversed(self.view.reports[-3:] if not self.notice else ())):
            origin = received.report.route[0]
            age = (self.view.tick - received.received_tick) / TICKS_PER_SECOND
            self.text(f"{age:.1f}s ago  /  from {origin.q}, {origin.r}", x, 480 + index * 23, MUTED, self.small)
        self.button(self.new_button, "New world  [R]", primary=True)
        self.button(self.fit_button, "Fit map  [F]")
        self.button(self.home_button, "Find capital  [H]")
        self.text("G  Show / hide hex grid", x, 705, MUTED, self.small)
        self.text("Esc  Close", x, 730, MUTED, self.small)
        self.text("Player view / reporting prototype", x, self.screen.get_height() - 66, INK, self.small)
        self.text("Capture operations come next.", x, self.screen.get_height() - 43, MUTED, self.small)
