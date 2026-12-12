import unittest
from unittest.mock import patch

from src.distrealms.game.match import Match
from src.distrealms.game.network import ReportNetwork
from src.distrealms.game.reports import Completion, Observation
from src.distrealms.game.rules import MatchRules
from src.distrealms.game.state import NodeState
from src.distrealms.world.hex import Hex
from src.distrealms.world.model import Terrain, Tile, World
from tests.support import advance_network, make_network


class ForwardingTests(unittest.TestCase):
    def test_an_independent_branch_keeps_delivering_when_another_relay_loses_bundles(self):
        original = make_network()
        branch = Hex(0, 1)
        original.state.world.tiles[branch] = Tile(Terrain.GRASS)
        original.state.nodes[branch] = NodeState(owner=0)
        network = ReportNetwork(original.state, interval_ticks=10, hop_ticks=5)
        transmit = network._transmit
        with patch.object(
            network,
            '_transmit',
            side_effect=lambda packet: transmit(packet) if packet.sender != Hex(1, 0) else None,
        ):
            advance_network(network, 50)
        self.assertIn(branch, network.knowledge[0].last_received)
        self.assertNotIn(Hex(2, 0), network.knowledge[0].last_received)

    def test_production_hops_take_two_seconds_and_long_routes_get_a_wait_budget(self):
        world = World(
            7, 8, {Hex(q, 0): Tile(Terrain.GRASS) for q in range(9)}, (Hex(0, 0), Hex(8, 0))
        )
        match = Match(world, MatchRules(report_loss_percent=0))
        knowledge = match.network.knowledge[0]
        for q in range(7):
            position = Hex(q, 0)
            match.state.nodes[position].owner = 0
            knowledge.observations[position] = Observation(0, position, 0)
            knowledge.source_expected_since[position] = 0
        target = Hex(7, 0)
        knowledge.observations[target] = Observation(None, Hex(6, 0), 0)
        match.start_capture(0, target)
        self.assertEqual(match.view_for(0).source_transit_ticks[Hex(6, 0)], 120)
        match.advance(8_000_000_000)
        view = match.view_for(0)
        self.assertFalse(view.source_overdue(Hex(6, 0)))
        self.assertFalse(view.operations[0].overdue(view.tick))
        self.assertNotIn(Hex(6, 0), view.last_received)
        match.advance(10_000_000_000)
        self.assertTrue(match.view_for(0).operations[0].confirmed)
        self.assertEqual(match.rules.report_hop_ticks, 20)

    def test_a_report_visits_each_relay_and_keeps_its_original_signature(self):
        network = make_network()
        network.hop_ticks = 20
        network.interval_ticks = 20
        network.send_completion(0, Hex(2, 0), Completion(1, Hex(2, 0), 'captured'))
        first = network.pending[0][2]
        report = first.reports[0]
        self.assertEqual((first.sender, first.receiver), (Hex(2, 0), Hex(1, 0)))
        advance_network(network, 20)
        forwarded = next(
            packet
            for _, _, packet in network.pending
            if any(r.id == report.id for r in packet.reports)
        )
        self.assertEqual((forwarded.sender, forwarded.receiver), (Hex(1, 0), Hex(0, 0)))
        self.assertEqual(
            next(r.signature for r in forwarded.reports if r.id == report.id), report.signature
        )
        self.assertEqual(network.knowledge[0].completions, {})
        advance_network(network, 20)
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
            advance_network(network, 80)
        bundle = next(
            packet
            for packet in sent
            if packet.sender == Hex(1, 0)
            and {r.route[0] for r in packet.reports} == {Hex(1, 0), Hex(2, 0)}
        )
        self.assertEqual(len(bundle.reports), 2)
        knowledge = network.knowledge[0]
        self.assertIn(Hex(0, 0), knowledge.last_received)
        self.assertNotIn(Hex(1, 0), knowledge.last_received)
        self.assertNotIn(Hex(2, 0), knowledge.last_received)

    def test_lost_leaf_message_does_not_stop_a_relays_own_observations(self):
        network = make_network()
        transmit = network._transmit
        with patch.object(
            network,
            '_transmit',
            side_effect=lambda packet: transmit(packet) if packet.sender != Hex(2, 0) else None,
        ):
            advance_network(network, 50)
        self.assertIn(Hex(1, 0), network.knowledge[0].last_received)
        self.assertNotIn(Hex(2, 0), network.knowledge[0].last_received)

    def test_a_link_lost_after_forwarding_does_not_erase_a_message_already_past_it(self):
        network = make_network()
        network.send_completion(0, Hex(2, 0), Completion(1, Hex(2, 0), 'captured'))
        advance_network(network, 5)
        network.state.nodes[Hex(2, 0)].owner = 1
        advance_network(network, 5)
        self.assertIn(1, network.knowledge[0].completions)
