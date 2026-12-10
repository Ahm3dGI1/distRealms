import unittest
from fractions import Fraction

from test_takeovers import border_match
from src.distrealms.game.network import routes_to_capital
from src.distrealms.world.hex import Hex


def compromised_match():
    match = border_match(capture_cost=20)
    match.start_capture(0, Hex(0, 0), disguised=True)
    match.advance(5_000_000_000)
    return match


class ConcealmentTests(unittest.TestCase):
    def test_a_second_concealed_takeover_preserves_the_existing_capacity_allocation(self):
        match = compromised_match()
        source = Hex(0, 0)
        capacity = [match.task_capacity(player) for player in (0, 1)]
        match.cross_check(1, source)
        match.advance(500_000_000)
        match.conceal(1, source)
        match.advance(5_000_000_000)
        self.assertEqual(match.state.nodes[source].owner, 1)
        self.assertEqual(match.state.nodes[source].disguised_for, 0)
        self.assertEqual([match.task_capacity(player) for player in (0, 1)], capacity)

    def test_concealment_preserves_reported_defenses_and_former_capacity(self):
        match = border_match(fortification_failure_percent=0)
        match.fortify(1, Hex(0, 0))
        capacity = match.task_capacity(1)
        match.advance(3_000_000_000)
        match.conceal(0, Hex(0, 0))
        match.advance(10_000_000_000)
        self.assertEqual(match.state.nodes[Hex(0, 0)].owner, 0)
        self.assertEqual(match.view_for(1).task_capacity, capacity)
        self.assertTrue(match.view_for(1).observations[Hex(0, 0)].fortified)

    def test_non_half_siphoning_carries_fractions_without_losing_compute(self):
        match = border_match(siphon_percent=33)
        match.conceal(0, Hex(0, 0))
        match.advance(5_000_000_000)
        before = sum(player.compute + player.income_remainder / 10 for player in match.state.players.values())
        match.advance(1_700_000_000)
        after = sum(player.compute + player.income_remainder / 10 for player in match.state.players.values())
        self.assertEqual(after - before, Fraction(119, 10))

    def test_orders_do_not_offer_a_free_oracle_for_hidden_control(self):
        match = compromised_match()
        balance = match.state.players[1].compute
        match.fortify(1, Hex(0, 0))
        self.assertEqual(match.state.players[1].compute, balance - match.rules.fortification_cost)
        self.assertFalse(match.state.nodes[Hex(0, 0)].fortified)
        match.state.players[1].compute = 100
        match.state.nodes[Hex(1, 0)].owner = 0
        match.state.nodes[Hex(1, 0)].disguised_for = 1
        operation = match.start_capture(1, Hex(1, -1))
        match.advance(100_000_000)
        self.assertEqual(match.operations[operation].completion.outcome, 'source_lost')

    def test_captured_node_keeps_old_reporting_links_and_lies_about_allegiance(self):
        match = compromised_match()
        target = Hex(0, 0)
        self.assertEqual(match.state.nodes[target].owner, 0)
        self.assertEqual(match.state.nodes[target].disguised_for, 1)
        self.assertEqual(match.view_for(0).observations[target].owner, 0)
        self.assertEqual(match.view_for(1).observations[target].owner, 1)
        self.assertIn(target, routes_to_capital(match.state, 1))
        self.assertEqual(match.view_for(1).operations, ())

    def test_production_is_split_exactly_without_duplicate_capacity(self):
        match = compromised_match()
        self.assertEqual(match.income_per_second(0), 3.5)
        self.assertEqual(match.income_per_second(1), 3.5)
        self.assertEqual(match.task_capacity(0), 3)
        self.assertEqual(match.task_capacity(1), 4)
        before = sum(player.compute for player in match.state.players.values())
        match.advance(10_000_000_000)
        self.assertEqual(sum(player.compute for player in match.state.players.values()), before + 70)
        self.assertTrue(all(type(player.compute) is int for player in match.state.players.values()))

    def test_concealed_foothold_can_launch_another_capture(self):
        match = compromised_match()
        operation = match.start_capture(0, Hex(1, 0))
        self.assertEqual(match.operations[operation].source, Hex(0, 0))
        match.advance(5_000_000_000)
        self.assertEqual(match.state.nodes[Hex(1, 0)].owner, 0)

    def test_neutral_and_capital_nodes_cannot_be_disguised(self):
        match = border_match()
        with self.assertRaises(ValueError):
            match.start_capture(0, Hex(-1, 1), disguised=True)
        match.state.nodes[Hex(0, 0)].owner = 0
        match.state.nodes[Hex(1, 0)].owner = 0
        match.advance(3_000_000_000)
        with self.assertRaises(ValueError):
            match.start_capture(0, Hex(2, 0), disguised=True)

    def test_fractional_siphoning_is_independent_of_frame_rate(self):
        first, second = compromised_match(), compromised_match()
        first.advance(3_250_000_000)
        for _ in range(65):
            second.advance(50_000_000)
        self.assertEqual(first.state, second.state)
