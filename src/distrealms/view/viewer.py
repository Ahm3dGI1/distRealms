import pygame

from ..world.hex import Hex
from ..world.model import World
from .camera import Camera, hex_at, tile_center
from .terrain import PLAYER_COLORS, TerrainRenderer
from .theme import CARD, DARK, EDGE, GOLD, GREEN, INK, MUTED, PAPER, font


class WorldViewer:
    subtitle = 'World preview'
    can_regenerate = True
    selection_divider = 153

    def __init__(self, screen: pygame.Surface, world: World):
        self.screen = screen
        self.world = world
        self.font = font(15)
        self.small = font(13)
        self.title = font(25, serif=True)
        self.heading = font(18, bold=True)
        self.number = font(24, bold=True)
        self.art = TerrainRenderer()
        self.camera = Camera(pygame.Rect(0, 0, 1, 1))
        self.selected: Hex | None = None
        self.log_open = False
        self.grid = False
        self.notice = ''
        self.layout()
        self.camera.fit(world.radius)

    @property
    def observations(self):
        return None

    @property
    def vision(self):
        return None

    @property
    def map_label(self):
        return f'World {self.world.seed}'

    @property
    def capitals(self):
        return {position: player for player, position in enumerate(self.world.capitals)}

    def layout(self):
        width, height = self.screen.get_size()
        self.camera.resize(pygame.Rect(0, 76, width, height - 76), self.world.radius)
        self.summary_rect = pygame.Rect(256, 0, width - 408, 76)
        self.new_button = pygame.Rect(width - 136, 20, 116, 34)
        self.details_rect = pygame.Rect(20, height - 258, 308, 238)
        self.close_button = pygame.Rect(
            self.details_rect.right - 38, self.details_rect.top + 10, 28, 28
        )
        self.hint_rect = pygame.Rect(20, 92, 330, 32)
        self.log_button = pygame.Rect(width - 206, 92, 186, 38)
        self.activity_bounds = pygame.Rect(width - 344, 140, 324, min(352, height - 224))
        self.player_rows = [
            pygame.Rect(self.activity_rect.left + 14, self.activity_rect.top + 44 + i * 46, 296, 40)
            for i in range(len(self.world.capitals))
        ]
        self.toolbar = pygame.Rect(width - 300, height - 62, 280, 42)
        x, y = self.toolbar.left + 6, self.toolbar.top + 5
        self.zoom_out_button = pygame.Rect(x, y, 30, 32)
        self.zoom_label = pygame.Rect(x + 32, y, 48, 32)
        self.zoom_in_button = pygame.Rect(x + 82, y, 30, 32)
        self.fit_button = pygame.Rect(x + 120, y, 64, 32)
        self.home_button = pygame.Rect(x + 190, y, 78, 32)

    @property
    def activity_height(self):
        return 60 + 46 * len(self.world.capitals)

    @property
    def activity_rect(self):
        rect = self.activity_bounds.copy()
        rect.height = min(rect.height, self.activity_height)
        return rect

    def replace_world(self, world: World):
        self.world = world
        self.selected = None
        self.notice = ''
        self.layout()
        self.camera.fit(world.radius)

    def focus_home(self):
        self.selected = next(iter(self.capitals))
        self.camera.focus(tile_center(self.selected), 0.75)

    def map_contains(self, point):
        overlays = [self.toolbar, self.log_button, self.hint_rect]
        if self.selected is not None:
            overlays.append(self.details_rect)
        if self.log_open:
            overlays.append(self.activity_rect)
        return self.camera.viewport.collidepoint(point) and not any(
            rect.collidepoint(point) for rect in overlays
        )

    def tile_at(self, point) -> Hex | None:
        if self.map_contains(point):
            position = hex_at(self.camera.to_world(point))
            if position in self.world.tiles:
                return position
        return None

    def handle_click(self, point):
        if self.log_button.collidepoint(point):
            self.log_open = not self.log_open
        elif self.selected is not None and self.close_button.collidepoint(point):
            self.selected = None
        elif self.log_open:
            for capital, rect in zip(self.world.capitals, self.player_rows):
                if rect.collidepoint(point):
                    self.selected = capital
                    self.camera.focus(tile_center(capital), max(0.65, self.camera.zoom))

    def text(self, text, x, y, color=INK, font=None):
        self.screen.blit((font or self.font).render(text, True, color), (x, y))

    def panel(self, rect):
        pygame.draw.rect(self.screen, (203, 207, 188), rect.move(0, 3), border_radius=10)
        pygame.draw.rect(self.screen, CARD, rect, border_radius=10)
        pygame.draw.rect(self.screen, EDGE, rect, 1, border_radius=10)

    def button(self, rect, text, primary=False, enabled=True):
        hovered = enabled and rect.collidepoint(pygame.mouse.get_pos())
        primary = primary and enabled
        color = (
            (72, 109, 83)
            if hovered and primary
            else GREEN
            if primary
            else (231, 235, 219)
            if hovered
            else CARD
        )
        pygame.draw.rect(self.screen, color, rect, border_radius=6)
        pygame.draw.rect(self.screen, GREEN if primary else EDGE, rect, 1, border_radius=6)
        label = self.small.render(text, True, MUTED if not enabled else CARD if primary else INK)
        self.screen.blit(label, label.get_rect(center=rect.center))

    def metric(self, x, label, value, detail=''):
        self.text(label, x, 13, (178, 195, 174), self.small)
        self.text(value, x, 32, CARD, self.number)
        if detail:
            self.text(detail, x + self.number.size(value)[0] + 8, 42, GOLD, self.small)

    def draw(self, seconds: float):
        width, height = self.screen.get_size()
        self.screen.fill(PAPER)
        hovered = self.tile_at(pygame.mouse.get_pos())
        self.art.draw(
            self.screen,
            self.world,
            self.camera,
            self.selected,
            hovered,
            self.grid,
            seconds,
            self.capitals,
            self.observations,
            self.vision,
        )
        self.draw_map_indicators()
        pygame.draw.rect(self.screen, DARK, (0, 0, width, 76))
        pygame.draw.polygon(self.screen, GOLD, self.art.polygon((28, 30), 0.15), 2)
        self.text('DistRealms', 48, 9, CARD, self.title)
        self.text(self.subtitle, 49, 43, (178, 195, 174), self.small)
        self.draw_summary()
        self.button(
            self.new_button,
            'New world [R]' if self.can_regenerate else 'Shared match',
            enabled=self.can_regenerate,
        )
        self.draw_overlays()
        self.panel(self.hint_rect)
        hint = self.notice or f'{self.map_label}  /  Drag to pan  /  G: grid'
        self.text(hint, self.hint_rect.left + 12, self.hint_rect.top + 7, MUTED, self.small)
        if self.selected is None:
            self.text(
                'Select a node to read its latest information', 20, height - 43, MUTED, self.small
            )
        self.panel(self.toolbar)
        self.button(self.zoom_out_button, '-')
        self.button(self.zoom_in_button, '+')
        label = self.small.render(f'{self.camera.zoom:.0%}', True, INK)
        self.screen.blit(label, label.get_rect(center=self.zoom_label.center))
        self.button(self.fit_button, 'Fit [F]')
        self.button(self.home_button, 'Home [H]')

    def draw_map_indicators(self):
        pass

    def draw_overlays(self):
        if self.selected is not None:
            self.panel(self.details_rect)
            self.draw_selection()
            self.button(self.close_button, 'x')
        self.button(self.log_button, self.log_label(), primary=self.log_open)
        if self.log_open:
            self.panel(self.activity_rect)
            self.draw_activity()

    def draw_summary(self):
        x = self.summary_rect.left
        self.metric(x, 'WORLD SIZE', str(len(self.world.tiles)), 'hexes')
        self.metric(x + self.summary_rect.width // 2, 'CAPITALS', str(len(self.world.capitals)))

    def log_label(self):
        return ('Hide' if self.log_open else 'Show') + ' capitals [L]'

    def selection_status(self):
        if self.selected in self.capitals:
            return f'Player {self.capitals[self.selected] + 1} capital'
        return (
            'Open ground'
            if self.world.tiles[self.selected].terrain.passable
            else 'Impassable terrain'
        )

    def selection_notes(self):
        return ['Full world preview', 'Ownership is visible in this mode.']

    def draw_selection(self):
        rect = self.details_rect
        x, y = rect.left + 18, rect.top
        tile = self.world.tiles[self.selected]
        self.text('NODE / ' + f'{self.selected.q}, {self.selected.r}', x, y + 15, MUTED, self.small)
        self.text(self.selection_status(), x, y + 45, font=self.heading)
        self.text(f'{tile.biome.value} / {tile.terrain.value}', x, y + 75, MUTED, self.small)
        icon = pygame.Rect(rect.right - 80, y + 83, 60, 60)
        pygame.draw.circle(self.screen, (233, 235, 218), icon.center, 30)
        name = (
            self.art.capital_name(self.capitals[self.selected])
            if self.selected in self.capitals
            else self.art.tile_name(tile)
        )
        if self.observations is not None and self.selected not in self.observations:
            name += '-unknown'
        sprite = self.art.sprite(name, 54)
        self.screen.blit(sprite, sprite.get_rect(center=icon.center))
        divider = y + self.selection_divider
        pygame.draw.line(self.screen, EDGE, (x, divider), (rect.right - 18, divider))
        for index, line in enumerate(self.selection_notes()):
            self.text(line, x, divider + 13 + index * 23, MUTED if index else GREEN, self.small)

    def draw_activity(self):
        self.text(
            'Starting capitals',
            self.activity_rect.left + 18,
            self.activity_rect.top + 14,
            font=self.heading,
        )
        for index, (capital, rect) in enumerate(zip(self.world.capitals, self.player_rows)):
            pygame.draw.circle(self.screen, PLAYER_COLORS[index], (rect.left + 10, rect.centery), 5)
            self.text(f'Player {index + 1}', rect.left + 25, rect.top + 2)
            self.text(
                f'Node {capital.q}, {capital.r} / click to locate',
                rect.left + 25,
                rect.top + 22,
                MUTED,
                self.small,
            )
