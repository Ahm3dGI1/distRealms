import json
import unittest

from test_concealment import compromised_match
from src.distrealms.multiplayer.codec import read_view, view_data
from src.distrealms.world.hex import Hex


class InspectionTests(unittest.TestCase):
    def test_independent_evidence_arrives_later_without_overwriting_the_claim(self):
        match = compromised_match()
        target = Hex(0, 0)
        before = match.state.players[1].compute
        match.cross_check(1, target)
        self.assertEqual(match.state.players[1].compute, before - 10)
        self.assertEqual(match.reserved_slots(1), 0)
        self.assertNotIn(target, match.view_for(1).inspections)
        match.advance(500_000_000)
        view = match.view_for(1)
        self.assertEqual(view.inspections[target].owner, 0)
        self.assertEqual(view.inspections[target].observer, Hex(1, 0))
        self.assertEqual(view.observations[target].owner, 1)
        self.assertNotIn(target, match.view_for(0).inspections)
        self.assertEqual(read_view(json.loads(json.dumps(view_data(view)))), view)
        inspection_report = next(r.report for r in view.reports if r.report.inspections)
        self.assertNotIn(target, inspection_report.route)

    def test_evidence_allows_reclaiming_a_node_still_reported_as_owned(self):
        match = compromised_match()
        target = Hex(0, 0)
        match.cross_check(1, target)
        match.advance(500_000_000)
        match.start_capture(1, target)
        match.advance(5_000_000_000)
        self.assertEqual(match.state.nodes[target].owner, 1)
        self.assertIsNone(match.state.nodes[target].disguised_for)
        self.assertEqual(match.income_per_second(1), 4)
        self.assertEqual(match.view_for(1).operations[-1].outcome, 'captured')
        self.assertNotIn(target, match.view_for(1).inspections)
        self.assertNotIn(target, match.view_for(1).inspection_started)

    def test_lost_reply_stays_uncertain_and_retry_is_deliberate(self):
        match = compromised_match()
        target = Hex(0, 0)
        match.network.loss_percent = 100
        match.cross_check(1, target)
        balance = match.state.players[1].compute
        with self.assertRaisesRegex(ValueError, 'Wait'):
            match.cross_check(1, target)
        self.assertEqual(match.state.players[1].compute, balance)
        match.advance(8_000_000_000)
        self.assertNotIn(target, match.view_for(1).inspections)
        match.network.loss_percent = 0
        match.cross_check(1, target)
        match.advance(500_000_000)
        self.assertEqual(match.view_for(1).inspections[target].owner, 0)

    def test_no_independent_path_does_not_charge_or_invent_evidence(self):
        match = compromised_match()
        balance = match.state.players[1].compute
        with self.assertRaisesRegex(ValueError, 'independent'):
            match.cross_check(1, Hex(2, 0))
        self.assertEqual(match.state.players[1].compute, balance)

    def test_a_second_compromised_witness_can_repeat_the_lie(self):
        match = compromised_match()
        witness = match.state.nodes[Hex(1, 0)]
        witness.owner, witness.disguised_for = 0, 1
        match.cross_check(1, Hex(0, 0))
        match.advance(500_000_000)
        self.assertEqual(match.view_for(1).inspections[Hex(0, 0)].owner, 1)

    def test_a_broken_return_route_drops_the_evidence(self):
        match = compromised_match()
        match.cross_check(1, Hex(0, 0))
        match.state.nodes[Hex(1, 0)].owner = 0
        match.advance(500_000_000)
        self.assertNotIn(Hex(0, 0), match.view_for(1).inspections)
