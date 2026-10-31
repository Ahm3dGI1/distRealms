import argparse
from pathlib import Path

from .world.generation import DEFAULT_RADIUS, MAX_RADIUS, MIN_RADIUS


def arguments(argv=None):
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
    args = parser.parse_args(argv)
    if not 0 <= args.message_loss <= 100:
        parser.error("--message-loss must be between 0 and 100")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if (args.host or args.test_match) and args.players != 2:
        parser.error("Shared testing currently supports exactly two players")
    if args.screenshot and (args.host or args.test_match):
        parser.error("--screenshot needs a single game or preview window")
    return parser, args

