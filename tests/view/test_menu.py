import os
import unittest
from types import SimpleNamespace

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from src.distrealms.view.menu import MenuView


class MenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def menu(self, size=(1280, 800), **kwargs):
        args = SimpleNamespace(seed=None, radius=9, message_loss=10, **kwargs)
        return MenuView(pygame.Surface(size), args)

    def key(self, menu, key, mod=0):
        return menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=mod))

    def test_select_and_start_each_mode_with_keyboard(self):
        menu = self.menu()
        for expected in ('vs_bot', 'sandbox', 'test_match', 'spectate', 'preview'):
            self.assertEqual(menu.selected_mode, expected)
            self.assertEqual(self.key(menu, pygame.K_RETURN), 'start')
            self.key(menu, pygame.K_DOWN)

    def test_seed_validation_stays_in_menu_and_blank_means_random(self):
        menu = self.menu()
        menu.focus = menu.seed_focus
        menu.handle_event(pygame.event.Event(pygame.TEXTINPUT, text='wrong'))
        self.assertIsNone(self.key(menu, pygame.K_RETURN))
        self.assertIn('whole number', menu.error)
        self.key(menu, pygame.K_DELETE)
        self.assertIsNone(menu.seed)
        menu.handle_event(pygame.event.Event(pygame.TEXTINPUT, text='-42'))
        self.assertEqual(self.key(menu, pygame.K_RETURN), 'start')
        self.assertEqual(menu.seed, -42)

    def test_settings_clamp_and_do_not_mutate_launch_arguments(self):
        args = SimpleNamespace(seed=42, radius=9, message_loss=10)
        menu = MenuView(pygame.Surface((800, 600)), args)
        menu.focus = menu.radius_focus
        for _ in range(30):
            self.key(menu, pygame.K_RIGHT)
        self.assertEqual(menu.radius, 20)
        for _ in range(30):
            self.key(menu, pygame.K_LEFT)
        self.assertEqual(menu.radius, 5)
        menu.focus = menu.loss_focus
        for _ in range(30):
            self.key(menu, pygame.K_RIGHT)
        self.assertEqual(menu.message_loss, 100)
        for _ in range(30):
            self.key(menu, pygame.K_LEFT)
        self.assertEqual(menu.message_loss, 0)
        self.assertEqual(vars(args), {'seed': 42, 'radius': 9, 'message_loss': 10})

    def test_click_mode_and_start(self):
        menu = self.menu()

        def click(rect):
            return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center)

        menu.handle_event(click(menu.mode_buttons[3]))
        self.assertEqual(menu.selected_mode, 'spectate')
        self.assertEqual(menu.handle_event(click(menu.start_button)), 'start')
        self.assertEqual(menu.handle_event(click(menu.quit_button)), 'quit')

    def test_keyboard_focus_can_reach_settings_and_quit(self):
        menu = self.menu()
        self.key(menu, pygame.K_TAB)
        self.assertEqual(self.key(menu, pygame.K_RETURN), 'start')
        self.assertEqual(menu.selected_mode, 'sandbox')
        menu.focus = 0
        self.key(menu, pygame.K_TAB, pygame.KMOD_SHIFT)
        self.assertEqual(menu.focus, menu.quit_focus)
        self.assertEqual(self.key(menu, pygame.K_RETURN), 'quit')
        self.assertEqual(self.key(menu, pygame.K_ESCAPE), 'quit')

    def test_menu_controls_fit_supported_window_sizes(self):
        for size in ((800, 600), (1280, 800), (1920, 1080)):
            menu = self.menu(size)
            bounds = menu.screen.get_rect()
            for rect in menu.focus_rects:
                self.assertTrue(bounds.contains(rect), (size, rect))
            self.assertFalse(menu.modes_rect.colliderect(menu.settings_rect))
            self.assertFalse(menu.start_button.colliderect(menu.quit_button))
            menu.draw(0)


if __name__ == '__main__':
    unittest.main()
