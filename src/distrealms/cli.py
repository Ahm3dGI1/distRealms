import argparse
from pathlib import Path

from .world.generation import DEFAULT_RADIUS, MAX_RADIUS, MIN_RADIUS


def arguments(argv=None):
    parser = argparse.ArgumentParser(description='DistRealms reporting prototype')
    parser.add_argument('--seed', type=int, help='Reuse a seed to reproduce a world')
    parser.add_argument(
        '--radius', type=int, choices=range(MIN_RADIUS, MAX_RADIUS + 1), default=DEFAULT_RADIUS
    )
    parser.add_argument('--players', type=int, choices=(2, 3, 4), default=2)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--menu', action='store_true', help='Open the main menu with these settings')
    mode.add_argument('--sandbox', action='store_true', help='Open a solo sandbox without the menu')
    mode.add_argument('--vs-bot', action='store_true', help='Play against a bot')
    mode.add_argument(
        '--preview', action='store_true', help='Show the full world for generation checks'
    )
    mode.add_argument(
        '--test-match', action='store_true', help='Open two player windows in one local match'
    )
    mode.add_argument(
        '--host', action='store_true', help='Run a local test host without a game window'
    )
    mode.add_argument(
        '--join', action='store_true', help='Join a local test host as the next player'
    )
    mode.add_argument(
        '--spectate', action='store_true', help='Watch two autonomous bots play a match'
    )
    parser.add_argument(
        '--speed', type=int, choices=(1, 2, 4, 8), default=1, help='Spectator simulation speed'
    )
    parser.add_argument(
        '--perspective', choices=('world', '1', '2'), default='world', help='Initial spectator view'
    )
    parser.add_argument(
        '--port', type=int, default=49720, help='Local host/join port (default: 49720)'
    )
    parser.add_argument(
        '--message-loss',
        type=int,
        default=10,
        metavar='PERCENT',
        help='Per-hop transmission loss from 0 to 100 percent (default: 10)',
    )
    parser.add_argument('--screenshot', type=Path, help='Save one frame to a PNG file and exit')
    args = parser.parse_args(argv)
    if not any(
        (
            args.menu,
            args.sandbox,
            args.vs_bot,
            args.preview,
            args.test_match,
            args.host,
            args.join,
            args.spectate,
            args.screenshot,
        )
    ):
        args.menu = True
    if not 0 <= args.message_loss <= 100:
        parser.error('--message-loss must be between 0 and 100')
    if not 1 <= args.port <= 65535:
        parser.error('--port must be between 1 and 65535')
    if (args.host or args.test_match or args.spectate or args.vs_bot) and args.players != 2:
        parser.error('Shared testing and bot modes support exactly two players')
    if not args.spectate and (args.speed != 1 or args.perspective != 'world'):
        parser.error('--speed and --perspective require --spectate')
    if args.screenshot and (args.host or args.test_match):
        parser.error('--screenshot needs a single game or preview window')
    return parser, args
