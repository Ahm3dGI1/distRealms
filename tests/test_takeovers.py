import unittest

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.world.hex import Hex, hexagon
from src.distrealms.world.model import Terrain, Tile, World


def border_match(**rules):
    world = World(7, 3, {p: Tile(Terrain.GRASS) for p in hexagon(3)},
                  (Hex(-2, 0), Hex(2, 0)))
    match = Match(world, MatchRules(**{'report_loss_percent': 0, **rules}))
    match.state.nodes[Hex(-1, 0)].owner = 0
    match.state.nodes[Hex(0, 0)].owner = 1
    match.state.nodes[Hex(1, 0)].owner = 1
    match.advance(3_000_000_000)
    return match


class TakeoverTests(unittest.TestCase):
    def test_enemy_takeover_is_private_and_waits_for_confirmation(self):
        match = border_match()
        target = Hex(0, 0)
        operation = match.start_capture(0, target)
        self.assertEqual(match.operations[operation].expected_owner, 1)
        self.assertEqual(match.view_for(1).operations, ())
        match.advance(4_000_000_000)
        self.assertEqual(match.state.nodes[target].owner, 0)
        self.assertEqual(match.view_for(0).observations[target].owner, 1)
        self.assertEqual(match.reserved_slots(0), 1)
        match.advance(1_000_000_000)
        self.assertEqual(match.view_for(0).observations[target].owner, 0)
        self.assertEqual(match.reserved_slots(0), 0)

    def test_target_changing_owner_during_takeover_fails_without_overwriting(self):
        match = border_match()
        match.start_capture(0, Hex(0, 0))
        match.state.nodes[Hex(0, 0)].owner = None
        match.advance(5_000_000_000)
        self.assertIsNone(match.state.nodes[Hex(0, 0)].owner)
        self.assertEqual(match.operations[1].completion.outcome, 'unavailable')

    def test_losing_launch_node_interrupts_enemy_takeover(self):
        match = border_match()
        match.start_capture(0, Hex(0, 0))
        match.state.nodes[Hex(-1, 0)].owner = 1
        match.advance(100_000_000)
        self.assertEqual(match.operations[1].completion.outcome, 'source_lost')
        self.assertEqual(match.state.nodes[Hex(0, 0)].owner, 1)
