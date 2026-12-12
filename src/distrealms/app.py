import os
import random
import time

import pygame

from .cli import arguments
from .game.bot_match import BotMatch
from .game.match import Match
from .game.rules import MatchRules
from .game.solo import SoloMatch
from .multiplayer.client import MatchClient
from .multiplayer.launcher import launch_test
from .multiplayer.server import LocalHost
from .view.menu import MenuView
from .view.player import PlayerViewer
from .view.spectator import SpectatorViewer
from .view.viewer import WorldViewer
from .world.generation import GenerationError, generate_world


def main():
    parser, args = arguments()
    menu_error = ''
    while True:
        from_menu = args.menu
        if from_menu and not show_menu(args, menu_error):
            return
        try:
            result = run_game(args)
        except (GenerationError, OSError, RuntimeError) as error:
            if not from_menu:
                parser.error(str(error))
            menu_error = str(error)
            args.menu = True
            continue
        if result != 'menu' and not (from_menu and args.test_match):
            return
        args.menu = True
        menu_error = ''


def show_menu(args, error=''):
    if args.screenshot:
        os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
        os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
    try:
        pygame.display.init()
        pygame.font.init()
        desktop = pygame.display.get_desktop_sizes()[0]
        size = (min(1280, max(800, desktop[0] - 96)), min(800, max(600, desktop[1] - 128)))
        screen = pygame.display.set_mode(size, pygame.RESIZABLE)
        pygame.display.set_caption('DistRealms')
        menu = MenuView(screen, args)
        menu.error = error
        clock = pygame.time.Clock()
        pygame.key.start_text_input()
        while True:
            for event in pygame.event.get():
                if event.type == pygame.VIDEORESIZE:
                    menu.screen = pygame.display.set_mode(
                        (max(800, event.w), max(600, event.h)), pygame.RESIZABLE
                    )
                    menu.layout()
                action = menu.handle_event(event)
                if action == 'quit':
                    return False
                if action == 'start':
                    args.seed, args.radius, args.message_loss = (
                        menu.seed,
                        menu.radius,
                        menu.message_loss,
                    )
                    for name in ('vs_bot', 'sandbox', 'test_match', 'spectate', 'preview'):
                        setattr(args, name, menu.selected_mode == name)
                    args.host = args.join = args.menu = False
                    args.players = 2
                    if not args.spectate:
                        args.speed, args.perspective = 1, 'world'
                    return True
            menu.draw(time.monotonic())
            pygame.display.flip()
            if args.screenshot:
                pygame.image.save(menu.screen, str(args.screenshot))
                return False
            clock.tick(60)
    except KeyboardInterrupt:
        return False
    finally:
        if pygame.display.get_init():
            pygame.key.stop_text_input()
        pygame.quit()


def run_game(args):
    remote = None
    rules = MatchRules(report_loss_percent=args.message_loss)
    try:
        if args.join:
            remote = MatchClient(args.port)
            remote.wait_ready()
            world = remote.world
        else:
            seed = (
                args.seed if args.seed is not None else random.SystemRandom().randrange(1_000_000)
            )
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
    except (GenerationError, OSError, RuntimeError):
        if remote is not None:
            remote.close()
        raise
    try:
        if args.screenshot:
            os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
            os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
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
        if args.preview:
            caption = 'World preview'
        elif args.spectate:
            caption = 'Bot spectator'
        elif remote is not None:
            caption = f'Shared test - Player {player_id + 1}'
        elif args.vs_bot:
            caption = 'Player vs bot'
        else:
            caption = 'Player view'
        pygame.display.set_caption(f'DistRealms - {caption}')
        clock = pygame.time.Clock()
        if args.preview:
            match = None
            viewer = WorldViewer(screen, world)
        elif args.spectate:
            match = BotMatch(world, rules)
            match.speed = args.speed
            viewer = SpectatorViewer(screen, world, match)
            viewer.set_perspective(
                None if args.perspective == 'world' else int(args.perspective) - 1
            )
        else:
            match = (
                remote
                if remote is not None
                else (SoloMatch if args.vs_bot else Match)(world, rules)
            )
            viewer = PlayerViewer(
                screen, world, match.view_for(player_id), shared=remote is not None
            )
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
                elif args.spectate:
                    speed = match.speed
                    match = BotMatch(world, rules)
                    match.speed = speed
                    viewer.replace_simulation(world, match)
                else:
                    match = (SoloMatch if args.vs_bot else Match)(world, rules)
                    viewer.replace_match(world, match.view_for(player_id))
                last_update = time.monotonic_ns()
            except GenerationError:
                viewer.notice = 'No valid starts; press R to retry.'

        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.VIDEORESIZE:
                    screen = pygame.display.set_mode(
                        (max(800, event.w), max(600, event.h)), pygame.RESIZABLE
                    )
                    viewer.screen = screen
                    viewer.layout()
                    dragging, drag_button, pressed_at = False, None, None
                elif event.type == pygame.KEYDOWN:
                    if args.spectate and viewer.handle_key(event.key):
                        pass
                    elif event.key == pygame.K_ESCAPE:
                        return None if remote is not None else 'menu'
                    elif event.key == pygame.K_r:
                        regenerate()
                    elif event.key == pygame.K_SPACE and args.vs_bot and match.state.winner is None:
                        match.paused = not match.paused
                        viewer.play_enabled = not match.paused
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
                            action = viewer.node_action_at(event.pos) if match is not None else None
                            operation = (
                                viewer.verification_at(event.pos) if match is not None else None
                            )
                            target = (
                                viewer.handle_click(event.pos)
                                if operation is None and action is None
                                else None
                            )
                            if match is not None and (
                                target is not None or operation is not None or action is not None
                            ):
                                try:
                                    if action is not None:
                                        name, node = action
                                        getattr(match, name)(player_id, node)
                                    elif operation is not None:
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
                    if (
                        event.button == 1
                        and not dragging
                        and pygame.Vector2(event.pos).distance_to(pressed_at) <= 4
                    ):
                        viewer.selected = viewer.tile_at(event.pos)
                    dragging, drag_button, pressed_at = False, None, None
                elif event.type == pygame.WINDOWFOCUSLOST:
                    dragging, drag_button, pressed_at = False, None, None
            now = time.monotonic_ns()
            if match is not None:
                match.advance(now - last_update)
                if args.spectate:
                    viewer.sync()
                else:
                    viewer.view = match.view_for(player_id)
                    viewer.play_enabled = viewer.view.winner is None and not (
                        args.vs_bot and match.paused
                    )
                    if args.vs_bot:
                        viewer.notice = (
                            'Paused / Space: resume'
                            if match.paused
                            else 'Vs bot / Space: pause / Esc: menu'
                        )
                if remote is not None:
                    viewer.play_enabled = remote.active and viewer.view.winner is None
                    viewer.notice = (
                        remote.error
                        or remote.notice
                        or ('Waiting for the second player...' if not remote.active else '')
                    )
                if viewer.view.winner is not None and not args.spectate:
                    result = 'Victory' if viewer.view.winner == player_id else 'Defeat'
                    viewer.notice = (
                        f'{result} / restart shared test' if remote else f'{result} / R: new world'
                    )
            last_update = now
            viewer.draw(time.monotonic() - started_at)
            pygame.display.flip()
            if args.screenshot:
                pygame.image.save(screen, str(args.screenshot))
                running = False
            clock.tick(60)
    except KeyboardInterrupt:
        pass
    finally:
        if remote is not None:
            remote.close()
        pygame.quit()
