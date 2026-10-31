from dataclasses import asdict

from ..game.operations import OperationView
from ..game.reports import Completion, Observation, PlayerView, ReceivedReport, Report
from ..world.hex import Hex
from ..world.model import Biome, Terrain, Tile, World

VERSION = 1
VIEW_VALUES = ('player_id', 'compute', 'income', 'task_capacity', 'tick', 'reserved_slots',
               'capture_cost', 'capture_ticks', 'capture_slots', 'report_timeout_ticks', 'verification_cost')


def public_world(world):
    return {'radius': world.radius,
            'tiles': [[p.q, p.r, tile.terrain.value, tile.variant, tile.biome.value]
                      for p, tile in world.tiles.items()]}


def read_world(data):
    tiles = {Hex(q, r): Tile(Terrain(terrain), variant, Biome(biome))
             for q, r, terrain, variant, biome in data['tiles']}
    return World(0, data['radius'], tiles, ())


def observations_data(observations):
    return [[p.q, p.r, o.owner, o.observer.q, o.observer.r, o.observed_tick, o.capital_for]
            for p, o in observations]


def read_observations(data):
    return tuple((Hex(q, r), Observation(owner, Hex(oq, or_), tick, capital))
                 for q, r, owner, oq, or_, tick, capital in data)


def view_data(view):
    data = {name: getattr(view, name) for name in VIEW_VALUES}
    data['capital'] = [view.capital.q, view.capital.r]
    data['observations'] = observations_data(view.observations.items())
    for name in ('last_received', 'source_expected_since'):
        data[name] = [[p.q, p.r, tick] for p, tick in getattr(view, name).items()]
    data['operations'] = [asdict(operation) | {'target': [operation.target.q, operation.target.r]}
                          for operation in view.operations]
    data['reports'] = [{
        'id': received.report.id, 'player_id': received.report.player_id,
        'route': [[p.q, p.r] for p in received.report.route],
        'observations': observations_data(received.report.observations),
        'completions': [[c.operation_id, c.target.q, c.target.r, c.outcome]
                        for c in received.report.completions],
        'received_tick': received.received_tick,
    } for received in view.reports]
    return data


def read_view(data):
    values = {name: data[name] for name in VIEW_VALUES}
    values['capital'] = Hex(*data['capital'])
    values['observations'] = dict(read_observations(data['observations']))
    for name in ('last_received', 'source_expected_since'):
        values[name] = {Hex(q, r): tick for q, r, tick in data[name]}
    values['operations'] = tuple(OperationView(**(operation | {'target': Hex(*operation['target'])}))
                                 for operation in data['operations'])
    values['reports'] = tuple(ReceivedReport(Report(
        report['id'], report['player_id'], tuple(Hex(*p) for p in report['route']),
        read_observations(report['observations']),
        tuple(Completion(id_, Hex(q, r), outcome) for id_, q, r, outcome in report['completions']),
    ), report['received_tick']) for report in data['reports'])
    return PlayerView(**values)
