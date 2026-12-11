import unittest
from unittest.mock import patch

from test_network import advance, make_network
from src.distrealms.game.reports import Completion
from src.distrealms.world.hex import Hex


class ForwardingTests(unittest.TestCase):
    def test_a_report_visits_each_relay_and_keeps_its_original_signature(self):
        network = make_network()
        network.hop_ticks = 20
        network.interval_ticks = 20
        network.send_completion(0, Hex(2, 0), Completion(1, Hex(2, 0), 'captured'))
        first = network.pending[0][2]
        report = first.reports[0]
        self.assertEqual((first.sender, first.receiver), (Hex(2, 0), Hex(1, 0)))
        advance(network, 20)
        forwarded = next(packet for _, _, packet in network.pending
                         if any(r.id == report.id for r in packet.reports))
        self.assertEqual((forwarded.sender, forwarded.receiver), (Hex(1, 0), Hex(0, 0)))
        self.assertEqual(next(r.signature for r in forwarded.reports if r.id == report.id), report.signature)
        self.assertEqual(network.knowledge[0].completions, {})
        advance(network, 20)
        self.assertIn(1, network.knowledge[0].completions)

    def test_relay_loss_drops_its_bundle_but_not_the_capitals_own_reports(self):
        network = make_network()
        network.interval_ticks = network.hop_ticks = 20
        sent = []
        transmit = network._transmit
        def drop_relay(packet):
            sent.append(packet)
            if packet.sender != Hex(1, 0):
                transmit(packet)
        with patch.object(network, '_transmit', side_effect=drop_relay):
            advance(network, 80)
        bundle = next(packet for packet in sent if packet.sender == Hex(1, 0)
                      and {r.route[0] for r in packet.reports} == {Hex(1, 0), Hex(2, 0)})
        self.assertEqual(len(bundle.reports), 2)
        knowledge = network.knowledge[0]
        self.assertIn(Hex(0, 0), knowledge.last_received)
        self.assertNotIn(Hex(1, 0), knowledge.last_received)
        self.assertNotIn(Hex(2, 0), knowledge.last_received)

    def test_lost_leaf_message_does_not_stop_a_relays_own_observations(self):
        network = make_network()
        transmit = network._transmit
        with patch.object(network, '_transmit', side_effect=lambda packet:
                          transmit(packet) if packet.sender != Hex(2, 0) else None):
            advance(network, 50)
        self.assertIn(Hex(1, 0), network.knowledge[0].last_received)
        self.assertNotIn(Hex(2, 0), network.knowledge[0].last_received)

    def test_a_link_lost_after_forwarding_does_not_erase_a_message_already_past_it(self):
        network = make_network()
        network.send_completion(0, Hex(2, 0), Completion(1, Hex(2, 0), 'captured'))
        advance(network, 5)
        network.state.nodes[Hex(2, 0)].owner = 1
        advance(network, 5)
        self.assertIn(1, network.knowledge[0].completions)
