from collections import Counter

import pygame

from ..world.hex import Hex
from ..world.model import Terrain, World
from .camera import Camera, hex_at
from .terrain import PLAYER_COLORS, TerrainRenderer

INK = (40, 51, 45)
MUTED = (104, 115, 103)
PAPER = (238, 235, 221)
SIDEBAR_WIDTH = 298


class WorldViewer:
    subtitle = "World generation"

    def __init__(self, screen: pygame.Surface, world: World):
        self.screen = screen
        self.world = world
        self.font = pygame.font.SysFont("segoeui", 17)
        self.small = pygame.font.SysFont("segoeui", 14)
        self.title = pygame.font.SysFont("georgia", 30)
        self.heading = pygame.font.SysFont("segoeui", 20, bold=True)
        self.art = TerrainRenderer()
        self.camera = Camera(pygame.Rect(0, 0, 1, 1))
        self.selected: Hex | None = None
        self.grid = False
        self.notice = ""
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
        self.camera.viewport = pygame.Rect(0, 78, width - SIDEBAR_WIDTH, height - 126)
        self.sidebar = pygame.Rect(width - SIDEBAR_WIDTH, 78, SIDEBAR_WIDTH, height - 78)
        self.new_button = pygame.Rect(width - 266, 552, 234, 40)
        self.fit_button = pygame.Rect(width - 266, 600, 234, 36)
        self.player_rows = [pygame.Rect(width - 278, 159 + index * 36, 258, 32)
                            for index in range(len(self.world.capitals))]

    def replace_world(self, world: World):
        self.world = world
        self.selected = None
        self.notice = ""
        self.camera.fit(world.radius)
        self.layout()

    def tile_at(self, point) -> Hex | None:
        if self.camera.viewport.collidepoint(point):
            position = hex_at(self.camera.to_world(point))
            if position in self.world.tiles:
                return position
        return None

    def text(self, text, x, y, color=INK, font=None):
        self.screen.blit((font or self.font).render(text, True, color), (x, y))

    def button(self, rect, text, primary=False):
        hovered = rect.collidepoint(pygame.mouse.get_pos())
        color = ((55, 85, 67) if hovered else (43, 70, 54)) if primary else ((220, 221, 204) if hovered else (228, 227, 212))
        pygame.draw.rect(self.screen, color, rect, border_radius=5)
        label = self.font.render(text, True, PAPER if primary else INK)
        self.screen.blit(label, label.get_rect(center=rect.center))

    def draw(self, seconds: float):
        width, height = self.screen.get_size()
        self.screen.fill(PAPER)
        hovered = self.tile_at(pygame.mouse.get_pos())
        self.art.draw(self.screen, self.world, self.camera, self.selected, hovered, self.grid, seconds,
                      self.capitals, self.observations)
        pygame.draw.rect(self.screen, (27, 43, 36), (0, 0, width, 78))
        self.text("DistRealms", 28, 14, PAPER, self.title)
        self.text(self.subtitle, 215, 30, (167, 187, 164), self.small)
        self.text(f"SEED  {self.world.seed}", width - 280, 24, PAPER, self.font)
        self.draw_sidebar()
        pygame.draw.rect(self.screen, (27, 43, 36), (0, height - 48, width - SIDEBAR_WIDTH, 48))
        self.text("Drag to pan   /   Scroll to zoom   /   Click to inspect", 24, height - 34, PAPER, self.small)
        self.text(f"{self.camera.zoom:.0%}", width - SIDEBAR_WIDTH - 64, height - 34, (167, 187, 164), self.small)

    def draw_sidebar(self):
        pygame.draw.rect(self.screen, PAPER, self.sidebar)
        x = self.sidebar.x + 25
        self.text("Starting positions", x, 106, font=self.heading)
        for index, (capital, rect) in enumerate(zip(self.world.capitals, self.player_rows)):
            if rect.collidepoint(pygame.mouse.get_pos()):
                pygame.draw.rect(self.screen, (224, 224, 206), rect, border_radius=5)
            pygame.draw.circle(self.screen, PLAYER_COLORS[index], (x + 9, rect.centery), 7)
            self.text(f"Player {index + 1}", x + 27, rect.y + 6)
            self.text(f"{capital.q}, {capital.r}", rect.right - 65, rect.y + 8, MUTED, self.small)
        y = 159 + len(self.world.capitals) * 36 + 14
        pygame.draw.line(self.screen, (208, 211, 192), (x, y), (self.sidebar.right - 25, y))
        if self.selected is not None:
            tile = self.world.tiles[self.selected]
            self.text(tile.terrain.value, x, y + 22, font=self.heading)
            self.text(f"Hex {self.selected.q}, {self.selected.r}", x, y + 54, MUTED)
            status = "Open for expansion" if tile.terrain.passable else "Impassable terrain"
            self.text(status, x, y + 85)
            if self.selected in self.world.capitals:
                index = self.world.capitals.index(self.selected)
                self.text(f"Player {index + 1}'s capital", x, y + 114)
        else:
            self.text("Explore the map", x, y + 22, font=self.heading)
            self.text("Select a tile to inspect its terrain.", x, y + 60, MUTED, self.small)
            self.text("Click a player to find their capital.", x, y + 84, MUTED, self.small)
        counts = Counter(tile.terrain for tile in self.world.tiles.values())
        self.text(f"{len(self.world.tiles)} hexes  /  Radius {self.world.radius}", x, 466, font=self.heading)
        self.text(f"{counts[Terrain.GRASS] + counts[Terrain.FOREST]} land   {counts[Terrain.WATER]} water   {counts[Terrain.HIGHLANDS]} highlands", x, 500, MUTED, self.small)
        self.button(self.new_button, "New world  [R]", primary=True)
        self.button(self.fit_button, "Fit map  [F]")
        self.text("G  Show / hide hex grid", x, 662, MUTED, self.small)
        self.text("Esc  Close preview", x, 687, MUTED, self.small)
        if self.notice:
            self.text(self.notice, x, 723, (148, 68, 52), self.small)
        self.text("Full map preview", x, self.screen.get_height() - 66, font=self.small)
        self.text("Scouting and fog of war come later.", x, self.screen.get_height() - 43, MUTED, self.small)
