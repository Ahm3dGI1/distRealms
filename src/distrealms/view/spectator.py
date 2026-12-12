import math

import pygame

from ..game.reports import Observation
from .camera import TILE_HEIGHT, TILE_WIDTH, tile_center
from .player import PlayerViewer
from .terrain import PLAYER_COLORS
from .theme import DARK, GOLD, MUTED
from .viewer import WorldViewer


class SpectatorViewer(PlayerViewer):
    def __init__(self, screen, world, simulation):
        self.simulation = simulation
        self.perspective = None
        super().__init__(screen, world, simulation.view_for(0))
        self.play_enabled = False
        self.selected = None
        self.camera.fit(world.radius)

    @property
    def subtitle(self):
        return (
            'Bot match / full map'
            if self.perspective is None
            else f'Bot {self.perspective + 1} / reported view'
        )

    @property
    def map_label(self):
        return 'Spectating / Space: pause / Tab: view'

    @property
    def observations(self):
        if self.perspective is not None:
            return self.view.observations
        state = self.simulation.match.state
        return {
            position: Observation(
                node.owner, position, state.tick, node.capital_for, node.fortified
            )
            for position, node in state.nodes.items()
        }

    @property
    def vision(self):
        return None if self.perspective is None else super().vision

    def layout(self):
        super().layout()
        self.watch_bar = pygame.Rect(20, 140, 426, 38)
        self.watch_buttons = [pygame.Rect(26 + index * 84, 143, 80, 32) for index in range(3)]
        self.pause_button = pygame.Rect(278, 143, 64, 32)
        self.speed_button = pygame.Rect(346, 143, 94, 32)

    def sync(self):
        self.view = self.simulation.view_for(0 if self.perspective is None else self.perspective)
        self.play_enabled = False

    def set_perspective(self, player):
        if player not in (None, 0, 1):
            raise ValueError('Unknown spectator perspective.')
        self.perspective = player
        self.sync()
        self.log_open = False
        self.selected = None
        self.focus_home()
        self.selected = None

    def replace_simulation(self, world, simulation):
        self.simulation = simulation
        self.sync()
        self.replace_world(world)
        self.focus_home()
        self.selected = None

    def focus_home(self):
        if self.perspective is None:
            self.camera.fit(self.world.radius)
        else:
            super().focus_home()

    def map_contains(self, point):
        return not self.watch_bar.collidepoint(point) and super().map_contains(point)

    def handle_key(self, key):
        if key in (pygame.K_1, pygame.K_2, pygame.K_3):
            self.set_perspective({pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: None}[key])
        elif key == pygame.K_TAB:
            self.set_perspective({None: 0, 0: 1, 1: None}[self.perspective])
        elif key == pygame.K_SPACE:
            self.simulation.paused = not self.simulation.paused
        elif key in (pygame.K_LEFTBRACKET, pygame.K_RIGHTBRACKET):
            factor = 2 if key == pygame.K_RIGHTBRACKET else 0.5
            self.simulation.speed = int(max(1, min(8, self.simulation.speed * factor)))
        else:
            return False
        return True

    def handle_click(self, point):
        for player, button in zip((0, 1, None), self.watch_buttons):
            if button.collidepoint(point):
                self.set_perspective(player)
                return None
        if self.pause_button.collidepoint(point):
            self.simulation.paused = not self.simulation.paused
        elif self.speed_button.collidepoint(point):
            self.simulation.speed = self.simulation.speed * 2 if self.simulation.speed < 8 else 1
        else:
            WorldViewer.handle_click(self, point)
        return None

    def node_action_at(self, point):
        return None

    def verification_at(self, point):
        return None

    def capture_blocker(self):
        return 'Bot-controlled / read only'

    def draw(self, seconds):
        state = self.simulation.match.state
        if state.winner is not None:
            self.notice = f'Bot {state.winner + 1} wins / R: new match'
        elif self.simulation.paused:
            self.notice = 'Paused / Space: resume / Tab: view'
        else:
            self.notice = (
                'Diamond: concealed / ring: capture'
                if self.perspective is None
                else 'Reported view / Tab: switch view'
            )
        super().draw(seconds)
        self.panel(self.watch_bar)
        for player, label, button in zip(
            (0, 1, None), ('1: Bot 1', '2: Bot 2', '3: World'), self.watch_buttons
        ):
            self.button(button, label, primary=self.perspective == player)
        self.button(self.pause_button, 'Resume' if self.simulation.paused else 'Pause')
        self.button(self.speed_button, f'Speed: {self.simulation.speed}x')

    def draw_summary(self):
        if self.perspective is not None:
            return super().draw_summary()
        for player in (0, 1):
            view = self.simulation.view_for(player)
            x = self.summary_rect.left + player * self.summary_rect.width // 2
            self.metric(x, f'BOT {player + 1} COMPUTE', str(view.compute), f'+{view.income:g}/s')

    def draw_selection(self):
        if self.perspective is None:
            WorldViewer.draw_selection(self)
        else:
            super().draw_selection()

    def selection_status(self):
        if self.perspective is not None:
            return super().selection_status()
        node = self.simulation.match.state.nodes.get(self.selected)
        if node is None:
            return 'Impassable terrain'
        return 'Neutral node' if node.owner is None else f'Controlled by Bot {node.owner + 1}'

    def selection_notes(self):
        if self.perspective is not None:
            return super().selection_notes()
        node = self.simulation.match.state.nodes.get(self.selected)
        if node is not None and node.disguised_for is not None:
            policy = (
                'Hides adjacent expansion'
                if node.reporting_mode == 'hide_expansion'
                else 'Maintains cover'
            )
            return [
                f'Concealed / reports allegiance to Bot {node.disguised_for + 1}',
                policy,
                'Full-map spectator knowledge only.',
            ]
        return ['Full map / actual simulation state', 'Bots receive only their own reports.']

    def draw_map_indicators(self):
        if self.perspective is not None:
            return super().draw_map_indicators()
        self.screen.set_clip(self.camera.viewport)
        for position, node in self.simulation.match.state.nodes.items():
            if node.disguised_for is not None:
                point = self.camera.to_screen(tile_center(position))
                if self.camera.viewport.collidepoint(point):
                    self.draw_conceal_marker(point, node.owner, node.disguised_for)
        for operation in self.simulation.match.operations.values():
            if operation.completion is not None:
                continue
            source = self.camera.to_screen(tile_center(operation.source))
            target = self.camera.to_screen(tile_center(operation.target))
            color = PLAYER_COLORS[operation.player_id]
            if operation.disguised:
                delta = target - source
                length = delta.length()
                if length:
                    direction = delta / length
                    for start in range(0, round(length), 9):
                        pygame.draw.line(
                            self.screen,
                            color,
                            source + direction * start,
                            source + direction * min(start + 5, length),
                            2,
                        )
            else:
                pygame.draw.line(self.screen, color, source, target, 2)
            radius = max(6, round(13 * self.camera.zoom))
            center = round(target.x), round(target.y)
            pygame.draw.circle(self.screen, DARK, center, radius, 3)
            elapsed = self.simulation.match.state.tick - operation.started_tick
            duration = max(1, operation.finishes_tick - operation.started_tick)
            progress = max(0.01, min(1, elapsed / duration))
            rect = pygame.Rect(center[0] - radius, center[1] - radius, radius * 2, radius * 2)
            pygame.draw.arc(
                self.screen, color, rect, -math.pi / 2, -math.pi / 2 + progress * math.tau, 3
            )
        self.screen.set_clip(None)

    def draw_conceal_marker(self, point, controller, allegiance):
        x = round(point.x + TILE_WIDTH * self.camera.zoom * 0.24)
        y = round(point.y - TILE_HEIGHT * self.camera.zoom * 0.2)
        size = max(4, min(9, round(10 * self.camera.zoom)))
        corners = [(x, y - size), (x + size, y), (x, y + size), (x - size, y)]
        pygame.draw.polygon(self.screen, DARK, corners)
        pygame.draw.polygon(self.screen, PLAYER_COLORS[controller], corners, 2)
        pygame.draw.circle(self.screen, PLAYER_COLORS[allegiance], (x, y), max(1, size // 3))

    def log_label(self):
        return super().log_label() if self.perspective is not None else 'Bot decisions [L]'

    @property
    def activity_height(self):
        return (
            super().activity_height
            if self.perspective is not None
            else 60 + 44 * max(1, len(self.simulation.events))
        )

    def draw_activity(self):
        if self.perspective is not None:
            return super().draw_activity()
        rect = self.activity_rect
        self.text('Bot decisions', rect.left + 18, rect.top + 14, font=self.heading)
        count = (rect.height - 44) // 44
        for index, event in enumerate(reversed(list(self.simulation.events)[-count:])):
            y = rect.top + 44 + index * 44
            self.text(
                f'{event.tick / 10:g}s / Bot {event.player_id + 1} / {event.action}',
                rect.left + 18,
                y,
                GOLD,
                self.small,
            )
            self.text(event.description, rect.left + 18, y + 18, MUTED, self.small)
