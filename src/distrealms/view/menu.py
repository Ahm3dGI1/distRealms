import math

import pygame

from .theme import CARD, DARK, EDGE, GOLD, GREEN, INK, MUTED, PAPER, font

MODES = (
    ('vs_bot', 'Play vs bot', 'Play a full match against a computer opponent.'),
    ('sandbox', 'Sandbox', 'Explore and experiment. No active opponent.'),
    ('test_match', 'Two-player local test', 'Two player windows on this computer.'),
    ('spectate', 'Watch bots', 'Watch two opponents explore, deceive and compete.'),
    ('preview', 'World preview', 'Inspect the terrain with the whole map visible.'),
)


class MenuView:
    def __init__(self, screen, args):
        self.screen = screen
        self.mode_index = next(
            (i for i, mode in enumerate(MODES) if getattr(args, mode[0], False)), 0
        )
        self.seed_text = '' if args.seed is None else str(args.seed)
        self.radius = args.radius
        self.message_loss = args.message_loss
        self.error = ''
        self.focus = self.mode_index
        self.seed_focus = len(MODES)
        self.radius_focus = self.seed_focus + 1
        self.loss_focus = self.seed_focus + 2
        self.start_focus = self.seed_focus + 3
        self.quit_focus = self.seed_focus + 4
        self.title = font(42, serif=True)
        self.heading = font(18, bold=True)
        self.body = font(15)
        self.small = font(13)
        self.layout()

    @property
    def selected_mode(self):
        return MODES[self.mode_index][0]

    @property
    def seed(self):
        return int(self.seed_text) if self.seed_text.strip() else None

    def layout(self):
        width, height = self.screen.get_size()
        margin = 32 if width < 1000 else 56
        gap = 24
        available = width - margin * 2 - gap
        left_width = round(available * 0.56)
        top = 154
        self.modes_rect = pygame.Rect(margin, top, left_width, height - top - 48)
        self.settings_rect = pygame.Rect(
            self.modes_rect.right + gap, top, available - left_width, 274
        )
        self.mode_buttons = [
            pygame.Rect(self.modes_rect.x + 14, top + 44 + i * 70, left_width - 28, 62)
            for i in range(len(MODES))
        ]
        x, y = self.settings_rect.x + 18, self.settings_rect.y + 52
        field_width = self.settings_rect.width - 36
        self.seed_rect = pygame.Rect(x, y + 20, field_width, 34)
        self.radius_rect = pygame.Rect(x, y + 94, field_width, 34)
        self.loss_rect = pygame.Rect(x, y + 168, field_width, 34)
        self.radius_buttons = self.step_buttons(self.radius_rect)
        self.loss_buttons = self.step_buttons(self.loss_rect)
        self.start_button = pygame.Rect(
            self.settings_rect.x, self.settings_rect.bottom + 18, self.settings_rect.width, 44
        )
        self.quit_button = pygame.Rect(
            self.settings_rect.right - 72, self.start_button.bottom + 12, 72, 30
        )
        self.focus_rects = [
            *self.mode_buttons,
            self.seed_rect,
            self.radius_rect,
            self.loss_rect,
            self.start_button,
            self.quit_button,
        ]

    @staticmethod
    def step_buttons(rect):
        return (
            pygame.Rect(rect.x, rect.y, 36, rect.height),
            pygame.Rect(rect.right - 36, rect.y, 36, rect.height),
        )

    def start(self):
        try:
            self.seed
        except ValueError:
            self.error = 'Use a whole number for the seed, or leave it blank.'
            self.focus = self.seed_focus
            return None
        self.error = ''
        return 'start'

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            return 'quit'
        if event.type == pygame.TEXTINPUT and self.focus == self.seed_focus:
            self.seed_text = (self.seed_text + event.text)[:24]
            self.error = ''
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            point = event.pos
            for index, rect in enumerate(self.mode_buttons):
                if rect.collidepoint(point):
                    self.mode_index = self.focus = index
                    return None
            if self.seed_rect.collidepoint(point):
                self.focus = self.seed_focus
            elif self.start_button.collidepoint(point):
                self.focus = self.start_focus
                return self.start()
            elif self.quit_button.collidepoint(point):
                return 'quit'
            for focus, buttons, attr, step, low, high in (
                (self.radius_focus, self.radius_buttons, 'radius', 1, 5, 20),
                (self.loss_focus, self.loss_buttons, 'message_loss', 5, 0, 100),
            ):
                for direction, rect in zip((-1, 1), buttons):
                    if rect.collidepoint(point):
                        self.focus = focus
                        setattr(
                            self, attr, max(low, min(high, getattr(self, attr) + direction * step))
                        )
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return 'quit'
            if event.key == pygame.K_TAB:
                step = -1 if getattr(event, 'mod', 0) & pygame.KMOD_SHIFT else 1
                self.focus = (self.focus + step) % len(self.focus_rects)
            elif event.key in (pygame.K_UP, pygame.K_DOWN):
                step = 1 if event.key == pygame.K_DOWN else -1
                if self.focus < len(MODES):
                    self.mode_index = self.focus = (self.focus + step) % len(MODES)
                else:
                    self.focus = (self.focus + step) % len(self.focus_rects)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if self.focus < len(MODES):
                    self.mode_index = self.focus
                return 'quit' if self.focus == self.quit_focus else self.start()
            elif event.key == pygame.K_SPACE and self.focus < len(MODES):
                self.mode_index = self.focus
            elif self.focus == self.seed_focus:
                if event.key == pygame.K_BACKSPACE:
                    self.seed_text = self.seed_text[:-1]
                    self.error = ''
                elif event.key == pygame.K_DELETE:
                    self.seed_text = ''
                    self.error = ''
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                direction = 1 if event.key == pygame.K_RIGHT else -1
                if self.focus == self.radius_focus:
                    self.radius = max(5, min(20, self.radius + direction))
                elif self.focus == self.loss_focus:
                    self.message_loss = max(0, min(100, self.message_loss + direction * 5))
        return None

    def text(self, value, point, color=INK, face=None):
        self.screen.blit((face or self.body).render(value, True, color), point)

    def wrapped(self, value, point, width, color=MUTED):
        x, y = point
        line = ''
        for word in value.split():
            candidate = f'{line} {word}'.strip()
            if self.small.size(candidate)[0] > width and line:
                self.text(line, (x, y), color, self.small)
                line, y = word, y + 17
            else:
                line = candidate
        self.text(line, (x, y), color, self.small)

    def panel(self, rect):
        pygame.draw.rect(self.screen, (211, 213, 195), rect.move(0, 3), border_radius=10)
        pygame.draw.rect(self.screen, CARD, rect, border_radius=10)
        pygame.draw.rect(self.screen, EDGE, rect, 1, border_radius=10)

    def button(self, rect, label, primary=False):
        hovered = rect.collidepoint(pygame.mouse.get_pos())
        color = GREEN if primary else (236, 238, 225) if hovered else CARD
        pygame.draw.rect(self.screen, color, rect, border_radius=6)
        pygame.draw.rect(self.screen, GREEN if primary else EDGE, rect, 1, border_radius=6)
        image = self.body.render(label, True, CARD if primary else INK)
        self.screen.blit(image, image.get_rect(center=rect.center))

    def draw_network(self, seconds):
        width = self.screen.get_width()
        center = pygame.Vector2(width - 135, 75)
        positions = [center] + [
            center + pygame.Vector2(math.cos(i * math.tau / 6), math.sin(i * math.tau / 6)) * 48
            for i in range(6)
        ]
        for point in positions[1:]:
            pygame.draw.line(self.screen, (71, 95, 78), center, point, 2)
        for index, point in enumerate(positions):
            corners = [
                point + pygame.Vector2(math.cos(i * math.tau / 6), math.sin(i * math.tau / 6)) * 14
                for i in range(6)
            ]
            pygame.draw.polygon(self.screen, (46, 67, 55), corners)
            pygame.draw.polygon(self.screen, GOLD if index == 0 else (119, 145, 118), corners, 2)
        progress = (seconds * 0.25) % 1
        point = positions[3].lerp(center, progress)
        pygame.draw.circle(self.screen, GOLD, point, 3)

    def draw(self, seconds):
        width, _ = self.screen.get_size()
        self.screen.fill(PAPER)
        pygame.draw.rect(self.screen, DARK, (0, 0, width, 146))
        left = self.modes_rect.left
        self.text('DistRealms', (left, 24), CARD, self.title)
        self.text('Build a network. Decide what to trust.', (left + 2, 84), (185, 204, 181))
        self.text('REAL-TIME STRATEGY', (left + 2, 112), GOLD, self.small)
        self.draw_network(seconds)
        self.panel(self.modes_rect)
        self.text(
            'CHOOSE A MODE', (self.modes_rect.x + 20, self.modes_rect.y + 16), MUTED, self.small
        )
        for index, (_, title, description) in enumerate(MODES):
            rect = self.mode_buttons[index]
            selected = index == self.mode_index
            pygame.draw.rect(
                self.screen, (235, 239, 223) if selected else CARD, rect, border_radius=6
            )
            pygame.draw.rect(
                self.screen,
                GREEN if selected else EDGE,
                rect,
                2 if selected else 1,
                border_radius=6,
            )
            if selected:
                pygame.draw.rect(
                    self.screen, GREEN, (rect.x, rect.y + 10, 4, rect.height - 20), border_radius=2
                )
            self.text(title, (rect.x + 15, rect.y + 8), face=self.heading)
            self.wrapped(description, (rect.x + 15, rect.y + 33), rect.width - 30)
        self.panel(self.settings_rect)
        x, y = self.settings_rect.x + 18, self.settings_rect.y + 17
        self.text('MATCH SETTINGS', (x, y), MUTED, self.small)
        for label, rect in (
            ('World seed', self.seed_rect),
            ('Map radius', self.radius_rect),
            ('Message loss per hop', self.loss_rect),
        ):
            self.text(label, (rect.x, rect.y - 20), MUTED, self.small)
        pygame.draw.rect(self.screen, PAPER, self.seed_rect, border_radius=5)
        pygame.draw.rect(self.screen, EDGE, self.seed_rect, 1, border_radius=5)
        seed_label = self.seed_text or (
            'Type a seed' if self.focus == self.seed_focus else 'Random each match'
        )
        while self.body.size(seed_label)[0] > self.seed_rect.width - 24:
            seed_label = seed_label[1:]
        self.text(
            seed_label,
            (self.seed_rect.x + 10, self.seed_rect.y + 7),
            INK if self.seed_text else MUTED,
        )
        if self.focus == self.seed_focus and int(seconds * 2) % 2 == 0:
            cursor = self.seed_rect.x + 11 + self.body.size(self.seed_text[-len(seed_label) :])[0]
            pygame.draw.line(
                self.screen,
                GREEN,
                (cursor, self.seed_rect.y + 8),
                (cursor, self.seed_rect.bottom - 8),
            )
        for rect, buttons, value in (
            (self.radius_rect, self.radius_buttons, str(self.radius)),
            (self.loss_rect, self.loss_buttons, f'{self.message_loss}%'),
        ):
            for label, button in zip(('-', '+'), buttons):
                self.button(button, label)
            image = self.body.render(value, True, INK)
            self.screen.blit(image, image.get_rect(center=rect.center))
        start_label = {
            'vs_bot': 'Play vs bot',
            'sandbox': 'Open sandbox',
            'test_match': 'Open player windows',
            'spectate': 'Watch match',
            'preview': 'Preview world',
        }[self.selected_mode]
        self.button(self.start_button, start_label + '  [Enter]', primary=True)
        self.button(self.quit_button, 'Quit')
        self.wrapped(
            self.error or 'Tab: move focus   Arrows: choose / adjust',
            (self.modes_rect.x, self.modes_rect.bottom + 15),
            width - left * 2,
            (156, 63, 53) if self.error else MUTED,
        )
        focus_rect = self.focus_rects[self.focus]
        pygame.draw.rect(self.screen, GOLD, focus_rect.inflate(6, 6), 2, border_radius=8)
