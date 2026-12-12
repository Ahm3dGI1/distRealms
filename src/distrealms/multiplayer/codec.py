from dataclasses import asdict

from ..game.operations import OperationView
from ..game.reports import (
    Completion,
    Inspection,
    Observation,
    PlayerView,
    ReceivedReport,
    Report,
    ReportingView,
)
from ..world.hex import Hex
from ..world.model import Biome, Terrain, Tile, World

VERSION = 7
OUTCOMES = ('captured', 'unavailable', 'source_lost', 'defended')
VIEW_VALUES = (
    'player_id',
    'compute',
    'income',
    'task_capacity',
    'tick',
    'reserved_slots',
    'capture_cost',
    'capture_ticks',
    'capture_slots',
    'report_timeout_ticks',
    'verification_cost',
    'winner',
    'fortification_cost',
    'fortification_failure_percent',
    'inspection_cost',
    'inspection_timeout_ticks',
    'rejected_reports',
    'report_interval_ticks',
    'report_hop_ticks',
)


def inspection_data(inspection):
    return [
        inspection.id,
        inspection.target.q,
        inspection.target.r,
        inspection.observer.q,
        inspection.observer.r,
        inspection.owner,
        inspection.observed_tick,
    ]


def read_inspection(data):
    identity, q, r, observer_q, observer_r, owner, tick = data
    return Inspection(identity, Hex(q, r), Hex(observer_q, observer_r), owner, tick)


def public_world(world):
    return {
        'radius': world.radius,
        'tiles': [
            [p.q, p.r, tile.terrain.value, tile.variant, tile.biome.value]
            for p, tile in world.tiles.items()
        ],
    }


def read_world(data):
    tiles = {
        Hex(q, r): Tile(Terrain(terrain), variant, Biome(biome))
        for q, r, terrain, variant, biome in data['tiles']
    }
    return World(0, data['radius'], tiles, ())


def observations_data(observations):
    return [
        [p.q, p.r, o.owner, o.observer.q, o.observer.r, o.observed_tick, o.capital_for, o.fortified]
        for p, o in observations
    ]


def read_observations(data):
    return tuple(
        (Hex(q, r), Observation(owner, Hex(observer_q, observer_r), tick, capital, fortified))
        for q, r, owner, observer_q, observer_r, tick, capital, fortified in data
    )


def report_data(received):
    report = received.report
    return {
        'id': report.id,
        'player_id': report.player_id,
        'route': [[p.q, p.r] for p in report.route],
        'observations': observations_data(report.observations),
        'completions': [
            [c.operation_id, c.target.q, c.target.r, c.outcome] for c in report.completions
        ],
        'received_tick': received.received_tick,
        'inspections': [inspection_data(inspection) for inspection in report.inspections],
        'signature': report.signature,
    }


def read_report(data):
    completions = []
    for operation_id, q, r, outcome in data['completions']:
        if outcome not in OUTCOMES:
            raise ValueError('Unknown capture outcome.')
        completions.append(Completion(operation_id, Hex(q, r), outcome))
    report = Report(
        id=data['id'],
        player_id=data['player_id'],
        route=tuple(Hex(*position) for position in data['route']),
        observations=read_observations(data['observations']),
        completions=tuple(completions),
        inspections=tuple(read_inspection(inspection) for inspection in data['inspections']),
        signature=data['signature'],
    )
    return ReceivedReport(report, data['received_tick'])


def view_data(view):
    data = {name: getattr(view, name) for name in VIEW_VALUES}
    data['capital'] = [view.capital.q, view.capital.r]
    data['observations'] = observations_data(view.observations.items())
    for name in (
        'last_received',
        'source_expected_since',
        'inspection_started',
        'source_transit_ticks',
        'inspection_deadlines',
    ):
        data[name] = [[p.q, p.r, tick] for p, tick in getattr(view, name).items()]
    data['operations'] = [
        asdict(operation) | {'target': [operation.target.q, operation.target.r]}
        for operation in view.operations
    ]
    data['reports'] = [report_data(received) for received in view.reports]
    data['inspections'] = [inspection_data(inspection) for inspection in view.inspections.values()]
    data['reporting'] = [
        [
            p.q,
            p.r,
            control.former_owner,
            control.mode,
            [[target.q, target.r, owner] for target, owner in control.claims],
        ]
        for p, control in view.reporting.items()
    ]
    return data


def read_view(data):
    values = {name: data[name] for name in VIEW_VALUES}
    failure = values['fortification_failure_percent']
    if type(failure) is not int or not 0 <= failure <= 100:
        raise ValueError('Fortification failure chance must be an integer from 0 to 100.')
    if any(
        operation['outcome'] is not None and operation['outcome'] not in OUTCOMES
        for operation in data['operations']
    ):
        raise ValueError('Unknown capture outcome.')
    values['capital'] = Hex(*data['capital'])
    values['observations'] = dict(read_observations(data['observations']))
    for name in (
        'last_received',
        'source_expected_since',
        'inspection_started',
        'source_transit_ticks',
        'inspection_deadlines',
    ):
        values[name] = {Hex(q, r): tick for q, r, tick in data[name]}
    values['operations'] = tuple(
        OperationView(**(operation | {'target': Hex(*operation['target'])}))
        for operation in data['operations']
    )
    values['reports'] = tuple(read_report(report) for report in data['reports'])
    inspections = (read_inspection(inspection) for inspection in data['inspections'])
    values['inspections'] = {inspection.target: inspection for inspection in inspections}
    values['reporting'] = {
        Hex(q, r): ReportingView(
            former, mode, tuple((Hex(tq, tr), owner) for tq, tr, owner in claims)
        )
        for q, r, former, mode, claims in data['reporting']
    }
    return PlayerView(**values)
