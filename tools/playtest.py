"""Run the spectator bots against generated maps without opening a window."""

import argparse
import json

from src.distrealms.game.bot_match import BotMatch
from src.distrealms.game.rules import MatchRules
from src.distrealms.world.generation import generate_world


def run(seed, radius, loss, seconds):
    game = BotMatch(generate_world(seed, radius), MatchRules(report_loss_percent=loss))
    match = game.match
    contact_tick = None
    for _ in range(seconds):
        game.advance(1_000_000_000)
        for player in (0, 1):
            view = game.view_for(player)
            if any(o.owner is not None and o.owner != player for o in view.observations.values()):
                contact_tick = match.state.tick if contact_tick is None else contact_tick
            assert type(view.compute) is int and view.compute >= 0
        production = sum(
            match.rules.capital_income if node.capital_for is not None else match.rules.node_income
            for node in match.state.nodes.values()
            if node.owner is not None
        )
        assert sum(match.income_per_second(player) for player in (0, 1)) == production
        if match.state.winner is not None:
            break
    return {
        'seed': seed,
        'radius': radius,
        'loss': loss,
        'seconds': match.state.tick / 10,
        'contact_seconds': None if contact_tick is None else contact_tick / 10,
        'winner': match.state.winner,
        'failed_captures': sum(
            op.completion is not None and op.completion.outcome != 'captured'
            for op in match.operations.values()
        ),
        'captures': len(match.operations),
        'concealed': game.counts['conceal'],
        'status_checks': game.counts['verify'],
        'cross_checks': game.counts['cross_check'],
        'fortifications': game.counts['fortify'],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=int, nargs='+', default=[7, 42, 105])
    parser.add_argument('--radius', type=int, choices=range(5, 21), default=9)
    parser.add_argument('--loss', type=int, choices=range(101), default=10)
    parser.add_argument('--seconds', type=int, default=300)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error('--seconds must be positive')
    for seed in args.seeds:
        print(json.dumps(run(seed, args.radius, args.loss, args.seconds)), flush=True)


if __name__ == '__main__':
    main()
