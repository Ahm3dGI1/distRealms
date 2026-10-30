import os
from pathlib import Path

import pygame

PAPER = (232, 229, 213)
CARD = (250, 248, 239)
INK = (41, 54, 48)
MUTED = (103, 112, 102)
EDGE = (206, 210, 191)
DARK = (32, 48, 42)
GREEN = (57, 92, 70)
GOLD = (225, 177, 88)
WATER = (102, 152, 164)


def font(size: int, bold=False, serif=False):
    family = "georgia" if serif else "segoeui"
    filename = family + ("b" if bold else "") + ".ttf"
    path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / filename
    if path.is_file():
        return pygame.font.Font(path, size)
    return pygame.font.SysFont("dejavuserif" if serif else "dejavusans", size, bold=bold)
