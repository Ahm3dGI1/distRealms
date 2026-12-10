"""Shared scenarios with short hops and fixed income for predictable event timing.

Economy tests use the current production defaults instead.
"""

from src.distrealms.game.match import Match
from src.distrealms.game.network import ReportNetwork
from src.distrealms.game.rules import MatchRules
from src.distrealms.game.state import MatchState
from src.distrealms.world.hex import Hex, hexagon
from src.distrealms.world.model import Terrain, Tile, World


def border_match(**rules):
    world = World(7, 3, {p: Tile(Terrain.GRASS) for p in hexagon(3)},
                  (Hex(-2, 0), Hex(2, 0)))
    settings = {'report_loss_percent': 0, 'report_hop_ticks': 5, 'node_income': 1}
    match = Match(world, MatchRules(**(settings | rules)))
    for position, player in ((Hex(-1, 0), 0), (Hex(0, 0), 1), (Hex(1, 0), 1)):
        match.state.nodes[position].owner = player
    match.advance(3_000_000_000)
    return match


def compromised_match(**rules):
    match = border_match(**({'capture_cost': 20} | rules))
    match.conceal(0, Hex(0, 0))
    match.advance(5_000_000_000)
    return match


def missing_completion(failed=False):
    world = World(7, 3, {p: Tile(Terrain.GRASS) for p in hexagon(3)},
                  (Hex(-2, 0), Hex(2, 0)))
    rules = MatchRules(report_loss_percent=0, report_hop_ticks=5,
                       capital_slots=1, node_income=1)
    match = Match(world, rules)
    match.advance(2_500_000_000)
    match.start_capture(0, Hex(-1, 0))
    if failed:
        match.state.nodes[Hex(-1, 0)].owner = 1
    match.network.loss_percent = 100
    match.advance(12_000_000_000)
    return match


def make_network(loss_percent=0, *, extra_land=()):
    tiles = {Hex(q, 0): Tile(Terrain.GRASS) for q in range(5)}
    tiles.update({position: Tile(Terrain.GRASS) for position in extra_land})
    world = World(7, 4, tiles, (Hex(0, 0), Hex(4, 0)))
    state = MatchState.from_world(world)
    state.nodes[Hex(1, 0)].owner = 0
    state.nodes[Hex(2, 0)].owner = 0
    return ReportNetwork(state, interval_ticks=10, hop_ticks=5, loss_percent=loss_percent)


def advance_network(network, ticks):
    for _ in range(ticks):
        network.state.tick += 1
        network.update()
