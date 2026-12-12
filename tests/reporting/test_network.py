import unittest

from src.distrealms.game.network import routes_to_capital
from src.distrealms.game.reports import Completion
from src.distrealms.world.hex import Hex
from tests.support import advance_network, make_network


class NetworkTests(unittest.TestCase):
    def test_complete_loss_preserves_old_map_and_drops_completions_too(self):
        network = make_network(loss_percent=100)
        self.assertTrue(network.send_completion(0, Hex(2, 0), Completion(1, Hex(2, 0), 'captured')))
        advance_network(network, 50)
        knowledge = network.knowledge[0]
        self.assertEqual(set(knowledge.observations), {Hex(0, 0)})
        self.assertEqual(knowledge.completions, {})
        self.assertEqual(knowledge.last_received, {})

    def test_partial_loss_is_repeatable_for_the_same_seed(self):
        first, second = make_network(45), make_network(45)
        advance_network(first, 100)
        advance_network(second, 100)
        self.assertEqual(first.knowledge, second.knowledge)
        self.assertEqual(first.pending, second.pending)
        reliable = make_network(0)
        advance_network(reliable, 100)
        self.assertLess(
            len(first.knowledge[0].seen_reports), len(reliable.knowledge[0].seen_reports)
        )
        self.assertGreater(len(first.knowledge[0].seen_reports), 0)

    def test_invalid_loss_rates_are_rejected(self):
        for value in (-1, 101, 0.5, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                make_network(value)

    def test_completion_follows_the_return_route_and_is_not_repeated_by_heartbeats(self):
        network = make_network()
        result = Completion(1, Hex(2, 0), 'captured')
        self.assertTrue(network.send_completion(0, Hex(2, 0), result))
        advance_network(network, 9)
        self.assertEqual(network.knowledge[0].completions, {})
        advance_network(network, 1)
        self.assertEqual(network.knowledge[0].completions, {1: result})
        self.assertEqual(network.knowledge[1].completions, {})
        advance_network(network, 30)
        reports = network.knowledge[0].reports
        self.assertTrue(reports)
        self.assertTrue(all(not received.report.completions for received in reports))

    def test_a_disconnected_node_cannot_deliver_a_completion(self):
        network = make_network()
        network.state.nodes[Hex(1, 0)].owner = 1
        self.assertFalse(
            network.send_completion(0, Hex(2, 0), Completion(1, Hex(2, 0), 'captured'))
        )
        advance_network(network, 30)
        self.assertEqual(network.knowledge[0].completions, {})

    def test_reports_wait_for_route_delay_and_do_not_reveal_distant_nodes(self):
        network = make_network()
        knowledge = network.knowledge[0]
        advance_network(network, 15)
        self.assertIn(Hex(2, 0), knowledge.observations)
        self.assertNotIn(Hex(3, 0), knowledge.observations)
        advance_network(network, 5)
        observation = knowledge.observations[Hex(3, 0)]
        self.assertIsNone(observation.owner)
        self.assertEqual(observation.observer, Hex(2, 0))
        self.assertEqual(observation.observed_tick, 10)
        self.assertNotIn(Hex(4, 0), knowledge.observations)

    def test_in_flight_observation_can_arrive_stale(self):
        network = make_network()
        advance_network(network, 10)
        network.state.nodes[Hex(3, 0)].owner = 1
        advance_network(network, 10)
        self.assertIsNone(network.knowledge[0].observations[Hex(3, 0)].owner)
        advance_network(network, 10)
        self.assertEqual(network.knowledge[0].observations[Hex(3, 0)].owner, 1)

    def test_broken_route_discards_pending_reports_and_keeps_old_knowledge(self):
        network = make_network()
        advance_network(network, 20)
        previous = network.knowledge[0].observations[Hex(3, 0)]
        network.state.nodes[Hex(1, 0)].owner = 1
        network.state.nodes[Hex(3, 0)].owner = 1
        advance_network(network, 30)
        self.assertEqual(network.knowledge[0].observations[Hex(3, 0)], previous)
        self.assertNotIn(Hex(2, 0), routes_to_capital(network.state, 0))

    def test_routes_use_owned_shortest_paths_and_ignore_other_players(self):
        network = make_network()
        routes = routes_to_capital(network.state, 0)
        self.assertEqual(routes[Hex(2, 0)], (Hex(2, 0), Hex(1, 0), Hex(0, 0)))
        self.assertNotIn(Hex(3, 0), routes)
        self.assertNotIn(Hex(4, 0), routes)
        self.assertEqual(routes_to_capital(network.state, 1), {Hex(4, 0): (Hex(4, 0),)})

    def test_new_reports_can_use_an_alternative_owned_route(self):
        branch = Hex(0, 1), Hex(1, 1)
        network = make_network(extra_land=branch)
        advance_network(network, 20)
        self.assertIsNone(network.knowledge[0].observations[Hex(3, 0)].owner)
        for position in branch:
            network.state.nodes[position].owner = 0
        network.state.nodes[Hex(1, 0)].owner = 1
        network.state.nodes[Hex(3, 0)].owner = 1
        advance_network(network, 24)
        self.assertIsNone(network.knowledge[0].observations[Hex(3, 0)].owner)
        advance_network(network, 1)
        observation = network.knowledge[0].observations[Hex(3, 0)]
        self.assertEqual(observation.owner, 1)
        self.assertEqual(observation.observer, Hex(2, 0))
        report = next(
            received.report
            for received in reversed(network.knowledge[0].reports)
            if received.report.route[0] == Hex(2, 0)
        )
        self.assertNotIn(Hex(1, 0), report.route)


if __name__ == '__main__':
    unittest.main()
