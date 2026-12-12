import unittest
from fractions import Fraction
from unittest.mock import patch

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.world.hex import Hex, hexagon
from src.distrealms.world.model import Terrain, Tile, World


def make_match(**rules):
    world = World(
        7, 3, {position: Tile(Terrain.GRASS) for position in hexagon(3)}, (Hex(-2, 0), Hex(2, 0))
    )
    match = Match(world, MatchRules(**{'report_loss_percent': 0, 'report_hop_ticks': 5, **rules}))
    match.advance(2_500_000_000)
    return match


class CaptureTests(unittest.TestCase):
    def test_capture_costs_compute_then_produces_income_before_confirmation(self):
        match = make_match()
        target = Hex(-1, 0)
        before = match.state.players[0].compute
        operation_id = match.start_capture(0, target)
        self.assertEqual(match.rules.capture_cost, 40)
        self.assertEqual(match.state.players[0].compute, before - match.rules.capture_cost)
        self.assertEqual(match.reserved_slots(0), 1)
        self.assertEqual(match.view_for(1).operations, ())
        match.advance(3_900_000_000)
        self.assertIsNone(match.state.nodes[target].owner)
        match.advance(100_000_000)
        self.assertEqual(match.state.nodes[target].owner, 0)
        self.assertEqual(match.income_per_second(0), Fraction(9, 4))
        self.assertEqual(match.state.players[0].compute, before - match.rules.capture_cost + 8)
        self.assertIsNone(match.view_for(0).observations[target].owner)
        operation = match.view_for(0).operations[0]
        self.assertFalse(operation.confirmed)
        self.assertIsNone(operation.outcome)
        self.assertEqual(match.reserved_slots(0), 1)
        match.advance(500_000_000)
        operation = match.view_for(0).operations[0]
        self.assertEqual(operation.id, operation_id)
        self.assertTrue(operation.confirmed)
        self.assertEqual(operation.outcome, 'captured')
        self.assertEqual(match.view_for(0).observations[target].owner, 0)
        self.assertEqual(match.reserved_slots(0), 0)
        balance = match.state.players[0].compute
        match.advance(1_000_000_000)
        self.assertEqual(match.state.players[0].compute, balance + 2)

    def test_rejected_commands_do_not_charge_or_reserve(self):
        match = make_match()
        for player, target in ((99, Hex(-1, 0)), (0, Hex(0, 0)), (0, Hex(-2, 0)), (0, Hex(20, 0))):
            with self.subTest(player=player, target=target), self.assertRaises(ValueError):
                match.start_capture(player, target)
        self.assertEqual(match.state.players[0].compute, 55)
        self.assertEqual(match.operations, {})
        match.start_capture(0, Hex(-1, 0))
        with self.assertRaisesRegex(ValueError, 'already assigned'):
            match.start_capture(0, Hex(-1, 0))
        self.assertEqual(match.state.players[0].compute, 55 - match.rules.capture_cost)
        self.assertEqual(match.reserved_slots(0), 1)

    def test_busy_or_unaffordable_work_waits_without_charging(self):
        match = make_match(capital_slots=1)
        match.start_capture(0, Hex(-1, 0))
        with self.assertRaisesRegex(ValueError, 'No free task slots'):
            match.start_capture(0, Hex(-2, 1))
        self.assertEqual(match.state.players[0].compute, 55 - match.rules.capture_cost)
        poor = make_match(starting_compute=0)
        with self.assertRaisesRegex(ValueError, 'Not enough compute'):
            poor.start_capture(0, Hex(-1, 0))
        self.assertEqual(poor.reserved_slots(0), 0)
        self.assertEqual(poor.state.players[0].compute, 5)

    def test_lost_source_cancels_work_without_a_refund_or_false_confirmation(self):
        match = make_match()
        target = Hex(-1, 0)
        match.start_capture(0, target)
        match.state.nodes[Hex(-2, 0)].owner = 1
        match.advance(5_000_000_000)
        self.assertIsNone(match.state.nodes[target].owner)
        self.assertEqual(match.operations[1].completion.outcome, 'source_lost')
        self.assertFalse(match.view_for(0).operations[0].confirmed)
        self.assertIsNone(match.view_for(0).operations[0].outcome)
        self.assertEqual(match.reserved_slots(0), 1)
        self.assertEqual(match.state.players[0].compute, 55 - match.rules.capture_cost)

    def test_stale_neutral_claim_cannot_overwrite_an_owned_node(self):
        match = make_match()
        target = Hex(-1, 0)
        match.start_capture(0, target)
        match.state.nodes[target].owner = 1
        match.advance(4_500_000_000)
        self.assertEqual(match.state.nodes[target].owner, 1)
        self.assertEqual(match.view_for(0).operations[0].outcome, 'unavailable')
        self.assertEqual(match.reserved_slots(0), 0)

    def test_simultaneous_captures_resolve_by_operation_id(self):
        match = make_match(capture_cost=20, node_income=1)
        match.start_capture(0, Hex(-1, 0))
        match.start_capture(1, Hex(1, 0))
        match.advance(4_500_000_000)
        match.start_capture(1, Hex(0, 0))
        match.start_capture(0, Hex(0, 0))
        match.advance(5_000_000_000)
        self.assertEqual(match.state.nodes[Hex(0, 0)].owner, 1)
        self.assertEqual(match.view_for(1).operations[-1].outcome, 'captured')
        self.assertEqual(match.view_for(0).operations[-1].outcome, 'unavailable')

    def test_default_cost_requires_income_before_a_second_capture(self):
        match = make_match()
        match.start_capture(0, Hex(-1, 0))
        match.advance(4_500_000_000)
        self.assertEqual(match.reserved_slots(0), 0)
        balance = match.state.players[0].compute
        self.assertLess(balance, match.rules.capture_cost)
        with self.assertRaisesRegex(ValueError, 'Not enough compute'):
            match.start_capture(0, Hex(-2, 1))
        self.assertEqual(match.state.players[0].compute, balance)
        self.assertEqual(len(match.operations), 1)
        match.advance(10_000_000_000)
        self.assertGreaterEqual(match.state.players[0].compute, match.rules.capture_cost)
        match.start_capture(0, Hex(-2, 1))
        self.assertEqual(len(match.operations), 2)

    def test_delivered_observation_alone_does_not_release_a_reservation(self):
        match = make_match()
        target = Hex(-1, 0)
        transmit = match.network._transmit

        def drop_completion(packet):
            if not any(report.completions for report in packet.reports):
                transmit(packet)

        with patch.object(match.network, '_transmit', side_effect=drop_completion):
            match.start_capture(0, target)
            match.advance(7_000_000_000)
        self.assertEqual(match.view_for(0).observations[target].owner, 0)
        self.assertEqual(match.reserved_slots(0), 1)
        self.assertFalse(match.view_for(0).operations[0].confirmed)
        match.advance(5_000_000_000)
        view = match.view_for(0)
        self.assertTrue(view.operations[0].overdue(view.tick))
        self.assertIsNone(view.operations[0].outcome)
        self.assertEqual(view.reserved_slots, 1)

    def test_capture_timing_is_independent_of_frame_rate(self):
        reference = make_match()
        reference.start_capture(0, Hex(-1, 0))
        reference.advance(5_000_000_000)
        for frames in (30, 144):
            match = make_match()
            match.start_capture(0, Hex(-1, 0))
            boundaries = [i * 5_000_000_000 // frames for i in range(frames + 1)]
            for start, end in zip(boundaries, boundaries[1:]):
                match.advance(end - start)
            self.assertEqual(match.state, reference.state)
            self.assertEqual(match.view_for(0), reference.view_for(0))

    def test_operation_rules_require_valid_costs_and_timeouts(self):
        for rules in (
            {'capture_cost': 0},
            {'capture_ticks': -1},
            {'capture_slots': True},
            {'verification_cost': 0},
            {'verification_timeout_ticks': 0},
            {'completion_timeout_ticks': 0},
            {'report_loss_percent': 101},
        ):
            with self.subTest(rules=rules), self.assertRaises(ValueError):
                MatchRules(**{'report_loss_percent': 0, 'report_hop_ticks': 5, **rules})


if __name__ == '__main__':
    unittest.main()
