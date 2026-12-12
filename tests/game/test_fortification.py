import unittest
from dataclasses import replace
from unittest.mock import Mock

from src.distrealms.game.rules import MatchRules
from src.distrealms.world.hex import Hex
from tests.support import border_match, compromised_match


class FortificationTests(unittest.TestCase):
    def test_failure_probability_accepts_boundaries_and_rejects_invalid_values(self):
        for chance in (0, 100):
            self.assertEqual(
                MatchRules(fortification_failure_percent=chance).fortification_failure_percent,
                chance,
            )
        for chance in (-1, 101, True, 0.3, '30'):
            with self.subTest(chance=chance), self.assertRaises(ValueError):
                MatchRules(fortification_failure_percent=chance)

    def test_a_fortified_capture_has_no_extra_time_and_can_succeed(self):
        match = border_match(fortification_failure_percent=0)
        target = Hex(0, 0)
        match.fortify(1, target)
        match.advance(2_000_000_000)
        self.assertTrue(match.view_for(0).observations[target].fortified)
        operation = match.start_capture(0, target)
        started = match.state.tick
        self.assertEqual(
            match.operations[operation].finishes_tick, started + match.rules.capture_ticks
        )
        match.advance(3_900_000_000)
        self.assertIsNone(match.operations[operation].completion)
        match.advance(100_000_000)
        self.assertEqual(match.operations[operation].completion.outcome, 'captured')
        self.assertEqual(match.state.nodes[target].owner, 0)
        self.assertFalse(match.state.nodes[target].fortified)
        self.assertEqual(match.reserved_slots(0), 1)

    def test_defense_keeps_ownership_and_compute_spent_until_confirmation(self):
        match = border_match(fortification_failure_percent=100)
        target = Hex(0, 0)
        match.fortify(1, target)
        original = replace(match.state.nodes[target])
        balance = match.state.players[0].compute
        operation = match.start_capture(0, target)
        self.assertEqual(match.state.players[0].compute, balance - match.rules.capture_cost)
        match.advance(4_000_000_000)
        self.assertEqual(match.state.nodes[target], original)
        self.assertEqual(match.operations[operation].completion.outcome, 'defended')
        self.assertEqual(match.state.players[0].compute, balance - match.rules.capture_cost + 12)
        self.assertEqual(match.reserved_slots(0), 1)
        self.assertIsNone(match.view_for(0).operations[-1].outcome)
        self.assertEqual(match.view_for(1).operations, ())
        match.advance(500_000_000)
        self.assertEqual(match.view_for(0).operations[-1].outcome, 'defended')
        self.assertEqual(match.reserved_slots(0), 0)

    def test_defended_concealed_capture_does_not_create_a_foothold(self):
        match = border_match(fortification_failure_percent=100)
        target = Hex(0, 0)
        match.fortify(1, target)
        capacity = [match.task_capacity(player) for player in (0, 1)]
        operation = match.conceal(0, target)
        match.advance(5_000_000_000)
        self.assertEqual(match.view_for(0).operations[-1].outcome, 'defended')
        self.assertEqual(match.state.nodes[target].owner, 1)
        self.assertIsNone(match.state.nodes[target].disguised_for)
        self.assertNotIn(target, match.view_for(0).reporting)
        self.assertEqual([match.task_capacity(player) for player in (0, 1)], capacity)
        self.assertEqual(
            match.operations[operation].finishes_tick - match.operations[operation].started_tick, 40
        )

    def test_defended_reclaim_preserves_concealed_control_and_evidence(self):
        match = compromised_match()
        match.rules = replace(match.rules, fortification_failure_percent=100)
        target = Hex(0, 0)
        match.fortify(0, target)
        match.cross_check(1, target)
        match.advance(500_000_000)
        evidence = match.view_for(1).inspections[target]
        match.start_capture(1, target)
        match.advance(5_000_000_000)
        self.assertEqual(match.view_for(1).operations[-1].outcome, 'defended')
        self.assertEqual(match.view_for(1).inspections[target], evidence)
        self.assertEqual(match.state.nodes[target].owner, 0)
        self.assertEqual(match.state.nodes[target].disguised_for, 1)
        self.assertTrue(match.state.nodes[target].fortified)

    def test_defended_capital_does_not_end_the_match(self):
        match = border_match(fortification_failure_percent=100)
        capital = match.state.world.capitals[1]
        match.state.nodes[Hex(0, 0)].owner = 0
        match.state.nodes[Hex(1, 0)].owner = 0
        match.fortify(1, capital)
        match.advance(3_000_000_000)
        match.start_capture(0, capital)
        match.advance(4_000_000_000)
        self.assertIsNone(match.state.winner)
        self.assertEqual(match.state.nodes[capital].owner, 1)
        self.assertEqual(match.operations[1].completion.outcome, 'defended')
        tick = match.state.tick
        match.advance(1_000_000_000)
        self.assertEqual(match.state.tick, tick + 10)

    def test_status_recovery_returns_the_same_defended_result_without_rerolling(self):
        match = border_match(fortification_failure_percent=30)
        match.fortify(1, Hex(0, 0))
        match.capture_random = Mock()
        match.capture_random.randrange.return_value = 0
        match.start_capture(0, Hex(0, 0))
        match.network.loss_percent = 100
        match.advance(12_000_000_000)
        match.verify_operation(0, 1)
        match.advance(8_000_000_000)
        self.assertEqual(match.reserved_slots(0), 1)
        match.network.loss_percent = 0
        match.verify_operation(0, 1)
        match.advance(500_000_000)
        self.assertEqual(match.view_for(0).operations[0].outcome, 'defended')
        self.assertEqual(match.reserved_slots(0), 0)
        match.capture_random.randrange.assert_called_once_with(100)

    def test_only_a_valid_fortified_target_uses_the_defense_roll(self):
        for failure in ('unfortified', 'unavailable', 'source_lost'):
            with self.subTest(failure=failure):
                match = border_match()
                target = Hex(0, 0)
                if failure != 'unfortified':
                    match.fortify(1, target)
                match.capture_random = Mock()
                match.start_capture(0, target)
                if failure == 'unavailable':
                    match.state.nodes[target].owner = None
                elif failure == 'source_lost':
                    match.state.nodes[Hex(-1, 0)].owner = 1
                match.advance(4_000_000_000)
                match.capture_random.randrange.assert_not_called()

    def test_capture_randomness_is_seeded_and_independent_of_report_randomness(self):
        first, second = border_match(), border_match()
        for _ in range(100):
            first.network.random.randrange(100)
        self.assertEqual(first.capture_random.getstate(), second.capture_random.getstate())
        for match in (first, second):
            match.fortify(1, Hex(0, 0))
            match.start_capture(0, Hex(0, 0))
        first.advance(4_000_000_000)
        for _ in range(40):
            second.advance(100_000_000)
        self.assertEqual(first.operations[1].completion, second.operations[1].completion)
        self.assertEqual(first.capture_random.getstate(), second.capture_random.getstate())

    def test_partial_chance_allows_both_defense_and_capture(self):
        for roll, expected in ((29, 'defended'), (30, 'captured')):
            with self.subTest(roll=roll):
                match = border_match(fortification_failure_percent=30)
                match.capture_random = Mock()
                match.capture_random.randrange.return_value = roll
                match.fortify(1, Hex(0, 0))
                match.start_capture(0, Hex(0, 0))
                match.advance(4_000_000_000)
                self.assertEqual(match.operations[1].completion.outcome, expected)
