from collections import Counter

import pygame

from ..world.hex import Hex
from ..world.model import Terrain, World
from .camera import Camera, hex_at, tile_center
from .terrain import PLAYER_COLORS, SPRITES, TerrainRenderer
from .theme import CARD, DARK, EDGE, GOLD, GREEN, INK, MUTED, PAPER, WATER, font


class WorldViewer:
    subtitle = 'World preview'

    def __init__(self, screen: pygame.Surface, world: World):
        self.screen = screen
        self.world = world
        self.font = font(15)
        self.small = font(13)
        self.title = font(25, serif=True)
        self.heading = font(18, bold=True)
        self.number = font(28, bold=True)
        self.art = TerrainRenderer()
        self.camera = Camera(pygame.Rect(0, 0, 1, 1))
        self.selected: Hex | None = None
        self.grid = False
        self.notice = ''
        self.layout()
        self.camera.fit(world.radius)

    @property
    def observations(self):
        return None

    @property
    def capitals(self):
        return {position: player for player, position in enumerate(self.world.capitals)}

    def layout(self):
        width, height = self.screen.get_size()
        sidebar_width = max(264, min(320, width // 4))
        self.sidebar = pygame.Rect(width - sidebar_width - 16, 88, sidebar_width, height - 104)
        viewport = pygame.Rect(16, 88, self.sidebar.left - 32, height - 160)
        self.camera.resize(viewport, self.world.radius)
        self.toolbar = pygame.Rect(viewport.left, viewport.bottom + 12, viewport.width, 44)
        self.new_button = pygame.Rect(self.sidebar.left, self.sidebar.bottom - 44, sidebar_width, 44)
        self.summary_rect = pygame.Rect(self.sidebar.left, 88, sidebar_width, 104)
        self.activity_rect = pygame.Rect(self.sidebar.left, 204, sidebar_width, 44 + 30 * len(self.world.capitals))
        self.details_rect = pygame.Rect(self.sidebar.left, self.activity_rect.bottom + 12, sidebar_width,
                                        self.new_button.top - self.activity_rect.bottom - 24)
        self.player_rows = [pygame.Rect(self.activity_rect.left + 12, self.activity_rect.top + 38 + i * 30,
                                        sidebar_width - 24, 28) for i in range(len(self.world.capitals))]
        y, right = self.toolbar.top + 6, self.toolbar.right - 6
        self.home_button = pygame.Rect(right - 72, y, 72, 32)
        self.fit_button = pygame.Rect(right - 134, y, 56, 32)
        self.zoom_in_button = pygame.Rect(right - 170, y, 30, 32)
        self.zoom_label = pygame.Rect(right - 216, y, 40, 32)
        self.zoom_out_button = pygame.Rect(right - 252, y, 30, 32)

    def replace_world(self, world: World):
        self.world = world
        self.selected = None
        self.notice = ''
        self.layout()
        self.camera.fit(world.radius)

    def focus_home(self):
        self.selected = next(iter(self.capitals))
        self.camera.focus(tile_center(self.selected), 0.75)

    def tile_at(self, point) -> Hex | None:
        if self.camera.viewport.collidepoint(point):
            position = hex_at(self.camera.to_world(point))
            if position in self.world.tiles:
                return position
        return None

    def text(self, text, x, y, color=INK, font=None):
        self.screen.blit((font or self.font).render(text, True, color), (x, y))

    def panel(self, rect):
        pygame.draw.rect(self.screen, (215, 218, 201), rect.move(0, 2), border_radius=9)
        pygame.draw.rect(self.screen, CARD, rect, border_radius=9)
        pygame.draw.rect(self.screen, EDGE, rect, 1, border_radius=9)

    def button(self, rect, text, primary=False):
        hovered = rect.collidepoint(pygame.mouse.get_pos())
        if primary:
            color = (72, 109, 83) if hovered else GREEN
        else:
            color = (231, 235, 219) if hovered else CARD
        pygame.draw.rect(self.screen, color, rect, border_radius=6)
        pygame.draw.rect(self.screen, GREEN if primary else EDGE, rect, 1, border_radius=6)
        label = self.small.render(text, True, CARD if primary else INK)
        self.screen.blit(label, label.get_rect(center=rect.center))

    def badge(self, text, x, y, color=GREEN):
        width = self.small.size(text)[0] + 20
        pygame.draw.rect(self.screen, (232, 236, 219), (x, y, width, 26), border_radius=5)
        self.text(text, x + 10, y + 4, color, self.small)

    def row(self, rect, label, value, y):
        self.text(label, rect.left + 16, y + 1, MUTED, self.small)
        self.text(value, rect.right - 16 - self.font.size(value)[0], y)

    def draw(self, seconds: float):
        width = self.screen.get_width()
        self.screen.fill(PAPER)
        hovered = self.tile_at(pygame.mouse.get_pos())
        self.art.draw(self.screen, self.world, self.camera, self.selected, hovered, self.grid, seconds,
                      self.capitals, self.observations)
        pygame.draw.rect(self.screen, EDGE, self.camera.viewport, 1, border_radius=8)
        pygame.draw.rect(self.screen, DARK, (0, 0, width, 72))
        corners = self.art.polygon((30, 33), 0.2)
        pygame.draw.polygon(self.screen, GOLD, corners, 2)
        pygame.draw.circle(self.screen, GOLD, (30, 33), 3)
        self.text('DistRealms', 56, 8, CARD, self.title)
        self.text(self.notice or self.subtitle, 58, 42,
                  (240, 183, 143) if self.notice else (178, 195, 174), self.small)
        seed = f'Seed {self.world.seed}'
        self.text(seed, width - self.small.size(seed)[0] - 24, 27, (196, 206, 187), self.small)
        self.draw_sidebar()
        self.panel(self.toolbar)
        self.text('Drag map / scroll to zoom', self.toolbar.left + 12, self.toolbar.top + 13, MUTED, self.small)
        self.button(self.zoom_out_button, '-')
        self.button(self.zoom_in_button, '+')
        label = self.small.render(f'{self.camera.zoom:.0%}', True, INK)
        self.screen.blit(label, label.get_rect(center=self.zoom_label.center))
        self.button(self.fit_button, 'Fit [F]')
        self.button(self.home_button, 'Home [H]')

    def draw_sidebar(self):
        for rect in (self.summary_rect, self.details_rect, self.activity_rect):
            self.panel(rect)
        self.draw_summary()
        self.draw_selection()
        self.draw_activity()
        self.button(self.new_button, 'Generate world [R]')

    def draw_summary(self):
        rect = self.summary_rect
        counts = Counter(tile.terrain for tile in self.world.tiles.values())
        self.text('GENERATED WORLD', rect.left + 16, rect.top + 12, MUTED, self.small)
        self.text(str(len(self.world.tiles)), rect.left + 16, rect.top + 33, font=self.number)
        self.text('hexes', rect.left + 88, rect.top + 48, MUTED, self.small)
        self.text(f'Radius {self.world.radius}', rect.right - 90, rect.top + 43)
        self.text(f'{counts[Terrain.WATER]} water / {counts[Terrain.HIGHLANDS]} highlands',
                  rect.left + 16, rect.top + 79, MUTED, self.small)

    def selection_status(self):
        if self.selected in self.capitals:
            return f'Player {self.capitals[self.selected] + 1} capital'
        return 'Traversable' if self.world.tiles[self.selected].terrain.passable else 'Impassable'

    def selection_rows(self):
        return [('Terrain', self.world.tiles[self.selected].terrain.value)]

    def draw_selection(self):
        rect = self.details_rect
        x, y = rect.left + 16, rect.top
        self.text('SELECTED PROVINCE', x, y + 12, MUTED, self.small)
        if self.selected is None:
            self.text('Explore your world', x, y + 39, font=self.heading)
            self.text('Click a province to inspect it.', x, y + 77, MUTED, self.small)
            return
        tile = self.world.tiles[self.selected]
        self.text('Capital' if self.selected in self.capitals else 'Province', x, y + 37, font=self.heading)
        self.text(f'{self.selected.q}, {self.selected.r}', x, y + 65, MUTED, self.small)
        if self.selected in self.capitals:
            name = 'castle'
        elif tile.terrain == Terrain.WATER:
            name = None
        else:
            names = SPRITES[tile.terrain]
            name = names[tile.variant % len(names)]
            if self.observations is not None and self.selected not in self.observations:
                name += '-unknown'
        icon = pygame.Rect(rect.right - 82, y + 23, 66, 66)
        pygame.draw.circle(self.screen, (233, 235, 218), icon.center, 33)
        if name:
            sprite = self.art.sprite(name, 58)
            self.screen.blit(sprite, sprite.get_rect(center=icon.center))
        else:
            pygame.draw.polygon(self.screen, WATER, self.art.polygon(icon.center, 0.35))
        self.badge(self.selection_status(), x, y + 96)
        row_y = 128 if rect.height < 164 else 136
        for index, (label, value) in enumerate(self.selection_rows()):
            self.row(rect, label, value, y + row_y + index * 27)

    def draw_activity(self):
        self.text('Starting positions', self.activity_rect.left + 16, self.activity_rect.top + 13, font=self.heading)
        for index, (capital, rect) in enumerate(zip(self.world.capitals, self.player_rows)):
            if rect.collidepoint(pygame.mouse.get_pos()):
                pygame.draw.rect(self.screen, (232, 236, 219), rect, border_radius=5)
            pygame.draw.circle(self.screen, PLAYER_COLORS[index], (rect.left + 10, rect.centery), 5)
            self.text(f'Player {index + 1}', rect.left + 25, rect.top + 4)
            self.text(f'{capital.q}, {capital.r}', rect.right - 55, rect.top + 6, MUTED, self.small)
