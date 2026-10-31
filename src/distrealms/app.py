import argparse
import os
from pathlib import Path
import random
import time

import pygame

from .game.match import Match
from .game.rules import MatchRules
from .multiplayer.client import MatchClient
from .multiplayer.launcher import launch_test
from .multiplayer.server import LocalHost
from .view.player import PlayerViewer
from .view.viewer import WorldViewer
from .world.generation import DEFAULT_RADIUS, MAX_RADIUS, MIN_RADIUS, GenerationError, generate_world


def arguments():
    parser = argparse.ArgumentParser(description="DistRealms reporting prototype")
    parser.add_argument("--seed", type=int, help="Reuse a seed to reproduce a world")
    parser.add_argument("--radius", type=int, choices=range(MIN_RADIUS, MAX_RADIUS + 1), default=DEFAULT_RADIUS)
    parser.add_argument("--players", type=int, choices=(2, 3, 4), default=2)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="Show the full world for generation checks")
    mode.add_argument("--test-match", action="store_true", help="Open two player windows in one local match")
    mode.add_argument("--host", action="store_true", help="Run a local test host without a game window")
    mode.add_argument("--join", action="store_true", help="Join a local test host as the next player")
    parser.add_argument("--port", type=int, default=49720, help="Local host/join port (default: 49720)")
    parser.add_argument("--message-loss", type=int, default=10, metavar="PERCENT",
                        help="Simulated report loss from 0 to 100 percent (default: 10)")
    parser.add_argument("--screenshot", type=Path, help="Save one frame to a PNG file and exit")
    args = parser.parse_args()
    if not 0 <= args.message_loss <= 100:
        parser.error("--message-loss must be between 0 and 100")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if (args.host or args.test_match) and args.players != 2:
        parser.error("Shared testing currently supports exactly two players")
    if args.screenshot and (args.host or args.test_match):
        parser.error("--screenshot needs a single game or preview window")
    return parser, args


def main():
    parser, args = arguments()
    remote = None
    rules = MatchRules(report_loss_percent=args.message_loss)
    try:
        if args.join:
            remote = MatchClient(args.port)
            remote.wait_ready()
            world = remote.world
        else:
            seed = args.seed if args.seed is not None else random.SystemRandom().randrange(1_000_000)
            world = generate_world(seed, args.radius, args.players)
        if args.host:
            host = LocalHost(Match(world, rules), args.port)
            print(f'Local test host on port {host.port}. Waiting for two players.', flush=True)
            try:
                host.serve()
            except KeyboardInterrupt:
                pass
            return
        if args.test_match:
            launch_test(world, rules)
            return
    except KeyboardInterrupt:
        if remote is not None:
            remote.close()
        return
    except (GenerationError, OSError, RuntimeError) as error:
        if remote is not None:
            remote.close()
        parser.error(str(error))
    if args.screenshot:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    pygame.display.init()
    pygame.font.init()
    desktop = pygame.display.get_desktop_sizes()[0]
    size = (min(1280, max(800, desktop[0] - 96)), min(800, max(600, desktop[1] - 128)))
    player_id = remote.view.player_id if remote is not None else 0
    if remote is not None:
        size = (max(800, min(960, (desktop[0] - 64) // 2)), size[1])
        left = 32 if player_id == 0 else max(32, desktop[0] - size[0] - 32)
        os.environ['SDL_VIDEO_WINDOW_POS'] = f'{left},64'
    screen = pygame.display.set_mode(size, pygame.RESIZABLE)
    caption = 'World preview' if args.preview else f'Shared test - Player {player_id + 1}' if remote else 'Player view'
    pygame.display.set_caption(f'DistRealms - {caption}')
    clock = pygame.time.Clock()
    if args.preview:
        match = None
        viewer = WorldViewer(screen, world)
    else:
        match = remote if remote is not None else Match(world, rules)
        viewer = PlayerViewer(screen, world, match.view_for(player_id), shared=remote is not None)
    running = True
    dragging = False
    drag_button = None
    pressed_at = None
    started_at = time.monotonic()
    last_update = time.monotonic_ns()

    def regenerate():
        nonlocal match, last_update
        if remote is not None:
            return
        seed = random.SystemRandom().randrange(1_000_000)
        try:
            world = generate_world(seed, args.radius, args.players)
            if args.preview:
                viewer.replace_world(world)
            else:
                match = Match(world, rules)
                viewer.replace_match(world, match.view_for(player_id))
            last_update = time.monotonic_ns()
        except GenerationError:
            viewer.notice = "No valid starts; press R to retry."

    try:
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.VIDEORESIZE:
                    screen = pygame.display.set_mode((max(800, event.w), max(600, event.h)), pygame.RESIZABLE)
                    viewer.screen = screen
                    viewer.layout()
                    dragging, drag_button, pressed_at = False, None, None
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_r:
                        regenerate()
                    elif event.key == pygame.K_f:
                        viewer.camera.fit(viewer.world.radius)
                    elif event.key == pygame.K_g:
                        viewer.grid = not viewer.grid
                    elif event.key == pygame.K_l:
                        viewer.log_open = not viewer.log_open
                    elif event.key == pygame.K_h:
                        viewer.focus_home()
                elif event.type == pygame.MOUSEWHEEL:
                    point = pygame.mouse.get_pos()
                    if viewer.map_contains(point):
                        viewer.camera.zoom_at(point, 1.15 ** max(-5, min(5, event.y)))
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    map_press = viewer.map_contains(event.pos)
                    if event.button == 1:
                        if viewer.new_button.collidepoint(event.pos):
                            regenerate()
                        elif viewer.fit_button.collidepoint(event.pos):
                            viewer.camera.fit(viewer.world.radius)
                        elif viewer.home_button.collidepoint(event.pos):
                            viewer.focus_home()
                        elif viewer.zoom_in_button.collidepoint(event.pos):
                            viewer.camera.zoom_at(viewer.camera.viewport.center, 1.15)
                        elif viewer.zoom_out_button.collidepoint(event.pos):
                            viewer.camera.zoom_at(viewer.camera.viewport.center, 1 / 1.15)
                        else:
                            operation = viewer.verification_at(event.pos) if match is not None else None
                            target = viewer.handle_click(event.pos) if operation is None else None
                            if match is not None and (target is not None or operation is not None):
                                try:
                                    if operation is not None:
                                        match.verify_operation(player_id, operation)
                                    else:
                                        match.start_capture(player_id, target)
                                    viewer.view = match.view_for(player_id)
                                    viewer.notice = ''
                                except ValueError as error:
                                    viewer.notice = str(error)
                    if event.button in (1, 2, 3) and map_press:
                        dragging = False
                        drag_button = event.button
                        pressed_at = event.pos
                elif event.type == pygame.MOUSEMOTION and pressed_at is not None:
                    delta = pygame.Vector2(event.pos) - pressed_at
                    if dragging:
                        viewer.camera.pan(event.rel)
                    elif delta.length() > 4:
                        dragging = True
                        viewer.camera.pan(delta)
                elif event.type == pygame.MOUSEBUTTONUP and event.button == drag_button:
                    if event.button == 1 and not dragging and pygame.Vector2(event.pos).distance_to(pressed_at) <= 4:
                        viewer.selected = viewer.tile_at(event.pos)
                    dragging, drag_button, pressed_at = False, None, None
                elif event.type == pygame.WINDOWFOCUSLOST:
                    dragging, drag_button, pressed_at = False, None, None
            now = time.monotonic_ns()
            if match is not None:
                match.advance(now - last_update)
                viewer.view = match.view_for(player_id)
                if remote is not None:
                    viewer.play_enabled = remote.active
                    viewer.notice = remote.error or remote.notice or ('Waiting for the second player...' if not remote.active else '')
            last_update = now
            viewer.draw(time.monotonic() - started_at)
            pygame.display.flip()
            if args.screenshot:
                pygame.image.save(screen, str(args.screenshot))
                running = False
            clock.tick(60)
    finally:
        if remote is not None:
            remote.close()
        pygame.quit()
