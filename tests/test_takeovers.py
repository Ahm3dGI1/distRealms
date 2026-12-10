import unittest

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.world.hex import Hex, hexagon
from src.distrealms.world.model import Terrain, Tile, World


def border_match(**rules):
    world = World(7, 3, {p: Tile(Terrain.GRASS) for p in hexagon(3)},
                  (Hex(-2, 0), Hex(2, 0)))
    match = Match(world, MatchRules(**{'report_loss_percent': 0, 'report_hop_ticks': 5, 'node_income': 1, **rules}))
    match.state.nodes[Hex(-1, 0)].owner = 0
    match.state.nodes[Hex(0, 0)].owner = 1
    match.state.nodes[Hex(1, 0)].owner = 1
    match.advance(3_000_000_000)
    return match


class TakeoverTests(unittest.TestCase):
    def test_new_rules_reject_invalid_security_and_defense_values(self):
        for rules in ({'fortification_cost': 0}, {'fortification_failure_percent': True}, {'inspection_cost': 0},
                      {'inspection_timeout_ticks': -1}, {'siphon_percent': 100}, {'siphon_percent': 0}):
            with self.subTest(rules=rules), self.assertRaises(ValueError):
                MatchRules(**rules)

    def test_simultaneous_capital_attacks_stop_at_the_first_valid_result(self):
        world = World(7, 1, {p: Tile(Terrain.GRASS) for p in hexagon(1)}, (Hex(0, 0), Hex(1, 0)))
        match = Match(world, MatchRules(report_loss_percent=0, report_hop_ticks=5))
        match.advance(2_500_000_000)
        match.start_capture(1, Hex(0, 0))
        match.start_capture(0, Hex(1, 0))
        match.advance(10_000_000_000)
        self.assertEqual(match.state.winner, 1)
        self.assertEqual(match.state.nodes[Hex(1, 0)].owner, 1)
        self.assertIsNone(match.operations[2].completion)

    def test_fortification_can_stop_an_attack_already_underway(self):
        match = border_match(fortification_failure_percent=100)
        match.start_capture(0, Hex(0, 0))
        match.advance(1_000_000_000)
        match.fortify(1, Hex(0, 0))
        match.advance(3_000_000_000)
        self.assertEqual(match.state.nodes[Hex(0, 0)].owner, 1)
        self.assertEqual(match.view_for(1).operations, ())
        self.assertEqual(match.operations[1].completion.outcome, 'defended')
        match.advance(4_000_000_000)
        self.assertEqual(match.state.nodes[Hex(0, 0)].owner, 1)
        self.assertTrue(match.state.nodes[Hex(0, 0)].fortified)

    def test_fortify_rejects_invalid_or_repeat_orders_without_charging(self):
        match = border_match()
        match.fortify(1, Hex(0, 0))
        balance = match.state.players[1].compute
        for player, target in ((1, Hex(0, 0)), (0, Hex(0, 0)), (1, Hex(30, 0))):
            with self.assertRaises(ValueError):
                match.fortify(player, target)
        self.assertEqual(match.state.players[1].compute, balance)

    def test_capital_capture_ends_play_immediately_and_freezes_income(self):
        match = border_match()
        match.state.nodes[Hex(0, 0)].owner = 0
        match.state.nodes[Hex(1, 0)].owner = 0
        match.advance(3_000_000_000)
        match.start_capture(0, Hex(2, 0))
        match.advance(10_000_000_000)
        self.assertEqual(match.state.winner, 0)
        self.assertEqual(match.view_for(1).winner, 0)
        tick, balance = match.state.tick, match.state.players[0].compute
        match.advance(100_000_000_000)
        self.assertEqual((match.state.tick, match.state.players[0].compute), (tick, balance))
        for action in (lambda: match.start_capture(0, Hex(0, 0)),
                       lambda: match.fortify(0, Hex(1, 0)), lambda: match.verify_operation(0, 1)):
            with self.assertRaisesRegex(ValueError, 'ended'):
                action()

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
