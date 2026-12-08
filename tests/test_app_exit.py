import os
import unittest
from unittest.mock import patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame

from src.distrealms import app


class AppExitTests(unittest.TestCase):
    def test_ctrl_c_exits_spectator_without_a_traceback_and_closes_pygame(self):
        with patch('sys.argv', ['main.py', '--spectate', '--seed', '42', '--radius', '5']), \
                patch('pygame.event.get', side_effect=KeyboardInterrupt), \
                patch('pygame.quit', wraps=pygame.quit) as quit_game:
            app.main()
        quit_game.assert_called_once()
        self.assertFalse(pygame.display.get_init())
