import argparse
import os
from pathlib import Path
import random
import time

import pygame

from .game.match import Match
from .view.camera import tile_center
from .view.player import PlayerViewer
from .view.viewer import WorldViewer
from .world.generation import DEFAULT_RADIUS, MAX_RADIUS, MIN_RADIUS, GenerationError, generate_world


def arguments():
    parser = argparse.ArgumentParser(description="DistRealms reporting prototype")
    parser.add_argument("--seed", type=int, help="Reuse a seed to reproduce a world")
    parser.add_argument("--radius", type=int, choices=range(MIN_RADIUS, MAX_RADIUS + 1), default=DEFAULT_RADIUS)
    parser.add_argument("--players", type=int, choices=(2, 3, 4), default=2)
    parser.add_argument("--preview", action="store_true", help="Show the full world for generation checks")
    parser.add_argument("--screenshot", type=Path, help="Save one frame to a PNG file and exit")
    return parser, parser.parse_args()


def main():
    parser, args = arguments()
    seed = args.seed if args.seed is not None else random.SystemRandom().randrange(1_000_000)
    try:
        world = generate_world(seed, args.radius, args.players)
    except GenerationError as error:
        parser.error(str(error))
    if args.screenshot:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    pygame.display.init()
    pygame.font.init()
    screen = pygame.display.set_mode((1440, 900), pygame.RESIZABLE)
    pygame.display.set_caption("DistRealms - World preview" if args.preview else "DistRealms - Player view")
    clock = pygame.time.Clock()
    if args.preview:
        match = None
        viewer = WorldViewer(screen, world)
    else:
        match = Match(world)
        viewer = PlayerViewer(screen, world, match.view_for(0))
    running = True
    dragging = False
    pressed_at = None
    drag_distance = 0.0
    started_at = time.monotonic()
    last_update = time.monotonic_ns()

    def regenerate():
        nonlocal match, last_update
        seed = random.SystemRandom().randrange(1_000_000)
        try:
            world = generate_world(seed, args.radius, args.players)
            if args.preview:
                viewer.replace_world(world)
            else:
                match = Match(world)
                viewer.replace_match(world, match.view_for(0))
            last_update = time.monotonic_ns()
        except GenerationError:
            viewer.notice = "No valid starts; press R to retry."

    try:
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.VIDEORESIZE:
                    screen = pygame.display.set_mode((max(1000, event.w), max(820, event.h)), pygame.RESIZABLE)
                    viewer.screen = screen
                    viewer.layout()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_r:
                        regenerate()
                    elif event.key == pygame.K_f:
                        viewer.camera.fit(viewer.world.radius)
                    elif event.key == pygame.K_g:
                        viewer.grid = not viewer.grid
                    elif event.key == pygame.K_h and not args.preview:
                        viewer.focus_home()
                elif event.type == pygame.MOUSEWHEEL:
                    point = pygame.mouse.get_pos()
                    if viewer.camera.viewport.collidepoint(point):
                        viewer.camera.zoom_at(point, 1.15 ** max(-5, min(5, event.y)))
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        if viewer.new_button.collidepoint(event.pos):
                            regenerate()
                        elif viewer.fit_button.collidepoint(event.pos):
                            viewer.camera.fit(viewer.world.radius)
                        elif not args.preview and viewer.home_button.collidepoint(event.pos):
                            viewer.focus_home()
                        else:
                            for capital, rect in zip(viewer.world.capitals, viewer.player_rows):
                                if rect.collidepoint(event.pos):
                                    viewer.selected = capital
                                    viewer.camera.center = tile_center(capital)
                                    viewer.camera.zoom = max(0.65, viewer.camera.zoom)
                    if event.button in (1, 2, 3) and viewer.camera.viewport.collidepoint(event.pos):
                        dragging = True
                        pressed_at = event.pos
                        drag_distance = 0
                elif event.type == pygame.MOUSEMOTION and dragging:
                    drag_distance += pygame.Vector2(event.rel).length()
                    if drag_distance > 4:
                        viewer.camera.pan(event.rel)
                elif event.type == pygame.MOUSEBUTTONUP and event.button in (1, 2, 3):
                    if event.button == 1 and pressed_at is not None and drag_distance <= 4:
                        viewer.selected = viewer.tile_at(event.pos)
                    dragging, pressed_at = False, None
                elif event.type == pygame.WINDOWFOCUSLOST:
                    dragging, pressed_at = False, None
            now = time.monotonic_ns()
            if match is not None:
                match.advance(now - last_update)
                viewer.view = match.view_for(0)
            last_update = now
            viewer.draw(time.monotonic() - started_at)
            pygame.display.flip()
            if args.screenshot:
                pygame.image.save(screen, str(args.screenshot))
                running = False
            clock.tick(60)
    finally:
        pygame.quit()
