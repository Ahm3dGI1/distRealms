import unittest

from src.distrealms.game.network import ReportNetwork, routes_to_capital
from src.distrealms.game.reports import Completion
from src.distrealms.game.state import MatchState, NodeState
from src.distrealms.world.hex import Hex
from src.distrealms.world.model import Terrain, Tile, World


def make_network(loss_percent=0):
    world = World(7, 4, {Hex(q, 0): Tile(Terrain.GRASS) for q in range(5)},
                  (Hex(0, 0), Hex(4, 0)))
    state = MatchState.from_world(world)
    state.nodes[Hex(1, 0)].owner = 0
    state.nodes[Hex(2, 0)].owner = 0
    return ReportNetwork(state, interval_ticks=10, hop_ticks=5, loss_percent=loss_percent)


def advance(network, ticks):
    for _ in range(ticks):
        network.state.tick += 1
        network.update()


class NetworkTests(unittest.TestCase):
    def test_complete_loss_preserves_old_map_and_drops_completions_too(self):
        network = make_network(loss_percent=100)
        self.assertTrue(network.send_completion(0, Hex(2, 0), Completion(1, Hex(2, 0), "captured")))
        advance(network, 50)
        knowledge = network.knowledge[0]
        self.assertEqual(set(knowledge.observations), {Hex(0, 0)})
        self.assertEqual(knowledge.completions, {})
        self.assertEqual(knowledge.last_received, {})

    def test_loss_is_seeded_and_independent_of_update_batching(self):
        first, second = make_network(45), make_network(45)
        advance(first, 100)
        for _ in range(10):
            advance(second, 10)
        self.assertEqual(first.knowledge, second.knowledge)
        self.assertEqual(first.pending, second.pending)
        reliable = make_network(0)
        advance(reliable, 100)
        self.assertLess(len(first.knowledge[0].seen_reports), len(reliable.knowledge[0].seen_reports))
        self.assertGreater(len(first.knowledge[0].seen_reports), 0)

    def test_invalid_loss_rates_are_rejected(self):
        for value in (-1, 101, 0.5, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                make_network(value)

    def test_completion_follows_the_return_route_and_is_not_repeated_by_heartbeats(self):
        network = make_network()
        result = Completion(1, Hex(2, 0), "captured")
        self.assertTrue(network.send_completion(0, Hex(2, 0), result))
        advance(network, 9)
        self.assertEqual(network.knowledge[0].completions, {})
        advance(network, 1)
        self.assertEqual(network.knowledge[0].completions, {1: result})
        self.assertEqual(network.knowledge[1].completions, {})
        advance(network, 30)
        reports = network.knowledge[0].reports
        self.assertTrue(reports)
        self.assertTrue(all(not received.report.completions for received in reports))

    def test_a_disconnected_node_cannot_deliver_a_completion(self):
        network = make_network()
        network.state.nodes[Hex(1, 0)].owner = 1
        self.assertFalse(network.send_completion(0, Hex(2, 0), Completion(1, Hex(2, 0), "captured")))
        advance(network, 30)
        self.assertEqual(network.knowledge[0].completions, {})

    def test_reports_wait_for_route_delay_and_do_not_reveal_distant_nodes(self):
        network = make_network()
        knowledge = network.knowledge[0]
        advance(network, 15)
        self.assertIn(Hex(2, 0), knowledge.observations)
        self.assertNotIn(Hex(3, 0), knowledge.observations)
        advance(network, 5)
        observation = knowledge.observations[Hex(3, 0)]
        self.assertIsNone(observation.owner)
        self.assertEqual(observation.observer, Hex(2, 0))
        self.assertEqual(observation.observed_tick, 10)
        self.assertNotIn(Hex(4, 0), knowledge.observations)

    def test_in_flight_observation_can_arrive_stale(self):
        network = make_network()
        advance(network, 10)
        network.state.nodes[Hex(3, 0)].owner = 1
        advance(network, 10)
        self.assertIsNone(network.knowledge[0].observations[Hex(3, 0)].owner)
        advance(network, 10)
        self.assertEqual(network.knowledge[0].observations[Hex(3, 0)].owner, 1)

    def test_broken_route_discards_pending_reports_and_keeps_old_knowledge(self):
        network = make_network()
        advance(network, 20)
        previous = network.knowledge[0].observations[Hex(3, 0)]
        network.state.nodes[Hex(1, 0)].owner = 1
        network.state.nodes[Hex(3, 0)].owner = 1
        advance(network, 30)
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
        network = make_network()
        for position in (Hex(0, 1), Hex(1, 1)):
            network.state.world.tiles[position] = Tile(Terrain.GRASS)
            network.state.nodes[position] = NodeState(owner=0)
        network.state.nodes[Hex(1, 0)].owner = 1
        route = routes_to_capital(network.state, 0)[Hex(2, 0)]
        self.assertEqual(route, (Hex(2, 0), Hex(1, 1), Hex(0, 1), Hex(0, 0)))


if __name__ == "__main__":
    unittest.main()
