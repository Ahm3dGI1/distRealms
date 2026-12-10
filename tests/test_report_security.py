from dataclasses import replace
import heapq
import unittest

from tests.support import compromised_match
from tests.support import advance_network, make_network
from src.distrealms.game.reports import Completion, Observation, Report
from src.distrealms.game.security import report_payload
from src.distrealms.world.hex import Hex


class ReportSecurityTests(unittest.TestCase):
    def test_tampering_with_signed_observations_is_rejected_before_receipt(self):
        network = make_network()
        advance_network(network, 10)
        due, identity, packet = heapq.heappop(network.pending)
        report = packet.reports[0]
        observation = Observation(1, report.route[0], 10)
        tampered = replace(report, observations=((Hex(1, 0), observation),))
        heapq.heappush(network.pending, (due, identity, replace(packet, reports=(tampered,))))
        advance_network(network, 5)
        self.assertEqual(network.invalid_reports[0], 1)
        knowledge = network.knowledge[0]
        self.assertEqual(knowledge.observations[Hex(1, 0)].owner, 0)
        self.assertNotIn(report.id, [received.report.id for received in knowledge.reports])
        self.assertNotIn(report.route[0], knowledge.last_received)

    def test_a_captured_node_retains_its_key_and_can_sign_its_own_lie(self):
        match = compromised_match()
        reports = [r.report for r in match.view_for(1).reports if r.report.route[0] == Hex(0, 0)]
        self.assertTrue(reports)
        report = reports[-1]
        self.assertTrue(match.network.security.verify(report))
        self.assertEqual(dict(report.observations)[Hex(0, 0)].owner, 1)
        self.assertEqual(match.state.nodes[Hex(0, 0)].owner, 0)

    def test_one_nodes_key_cannot_impersonate_another_source(self):
        security = make_network().security
        report = Report(1, 0, (Hex(0, 0),), ())
        signature = security.private_keys[Hex(1, 0)].sign(report_payload(report)).hex()
        self.assertFalse(security.verify(replace(report, signature=signature)))

    def test_replays_and_older_source_messages_are_not_accepted(self):
        security = make_network().security
        old = security.sign(Report(1, 0, (Hex(0, 0),), ()))
        new = security.sign(Report(2, 0, (Hex(0, 0),), ()))
        self.assertEqual(security.accept(new), 'accepted')
        self.assertEqual(security.accept(new), 'replay')
        self.assertEqual(security.accept(old), 'replay')

    def test_heartbeats_do_not_suppress_a_late_completion_from_another_stream(self):
        security = make_network().security
        result = Completion(1, Hex(1, 0), 'captured')
        completion = security.sign(Report(1, 0, (Hex(0, 0),), (), (result,)))
        heartbeat = security.sign(Report(2, 0, (Hex(0, 0),), ()))
        self.assertEqual(security.accept(heartbeat), 'accepted')
        self.assertEqual(security.accept(completion), 'accepted')

    def test_signed_claims_cannot_attribute_observations_to_another_witness(self):
        security = make_network().security
        report = Report(1, 0, (Hex(0, 0),), ((Hex(2, 0), Observation(0, Hex(1, 0), 1)),))
        self.assertFalse(security.verify(security.sign(report)))
