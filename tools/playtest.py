"""Run scripted players against generated maps without opening a window."""

import argparse
import json

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.world.generation import generate_world
from src.distrealms.world.hex import Hex


def issue_orders(match, player, counts):
    view = match.view_for(player)
    if view.winner is not None:
        return
    for operation in view.operations:
        if (operation.overdue(view.tick) and not operation.verification_pending(view.tick)
                and view.compute >= view.verification_cost):
            match.verify_operation(player, operation.id)
            counts['status_checks'] += 1
            view = match.view_for(player)
    capital = view.observations[view.capital]
    if view.compute >= 100 and not capital.fortified:
        try:
            match.fortify(player, view.capital)
        except ValueError:
            pass
        else:
            counts['fortifications'] += 1
        view = match.view_for(player)
    own = {position for position, observation in view.observations.items() if observation.owner == player}
    enemies = {position for position, observation in view.observations.items()
               if observation.owner is not None and observation.owner != player}
    expected_income = sum(2 if position == view.capital else 1 for position in own)
    if view.income < expected_income and view.compute >= view.inspection_cost:
        for target in sorted(own, key=lambda p: min((p.distance(enemy) for enemy in enemies), default=0)):
            try:
                match.cross_check(player, target)
            except ValueError:
                continue
            counts['cross_checks'] += 1
            break
    pending = {operation.target for operation in view.operations if not operation.confirmed}
    capitals = [p for p, observation in view.observations.items()
                if observation.capital_for is not None and observation.owner != player]
    destination = capitals[0] if capitals else Hex(0, 0)
    candidates = [p for p, observation in view.observations.items()
                  if p not in pending and any(neighbor in own for neighbor in p.neighbors())
                  and (observation.owner != player or
                       (p in view.inspections and view.inspections[p].owner != player))]
    candidates.sort(key=lambda p: (p not in capitals, p.distance(destination), p))
    for target in candidates:
        current = match.view_for(player)
        if current.compute < current.capture_cost or current.reserved_slots >= current.task_capacity:
            break
        observation = current.observations[target]
        concealed = (observation.owner is not None and observation.owner != player
                     and observation.capital_for is None and (target.q + target.r + player) % 3 == 0)
        match.start_capture(player, target, disguised=concealed)
        counts['captures'] += 1
        counts['concealed'] += int(concealed)


def run(seed, radius, loss, seconds):
    match = Match(generate_world(seed, radius), MatchRules(report_loss_percent=loss))
    counts = dict.fromkeys(('captures', 'concealed', 'status_checks', 'cross_checks', 'fortifications'), 0)
    contact_tick = None
    for second in range(seconds):
        for player in (second % 2, 1 - second % 2):
            issue_orders(match, player, counts)
        match.advance(1_000_000_000)
        for player in (0, 1):
            view = match.view_for(player)
            if any(o.owner is not None and o.owner != player for o in view.observations.values()):
                contact_tick = match.state.tick if contact_tick is None else contact_tick
            assert type(view.compute) is int and view.compute >= 0
        production = sum(match.rules.capital_income if node.capital_for is not None else match.rules.node_income
                         for node in match.state.nodes.values() if node.owner is not None)
        assert sum(match.income_per_second(player) for player in (0, 1)) == production
        if match.state.winner is not None:
            break
    return {'seed': seed, 'radius': radius, 'loss': loss, 'seconds': match.state.tick / 10,
            'contact_seconds': None if contact_tick is None else contact_tick / 10,
            'winner': match.state.winner, 'failed_captures': sum(
                op.completion is not None and op.completion.outcome != 'captured' for op in match.operations.values()),
            **counts}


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
