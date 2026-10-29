import unittest

from src.distrealms.game.network import ReportNetwork, routes_to_capital
from src.distrealms.game.state import MatchState, NodeState
from src.distrealms.world.hex import Hex
from src.distrealms.world.model import Terrain, Tile, World


def make_network():
    world = World(7, 4, {Hex(q, 0): Tile(Terrain.GRASS) for q in range(5)},
                  (Hex(0, 0), Hex(4, 0)))
    state = MatchState.from_world(world)
    state.nodes[Hex(1, 0)].owner = 0
    state.nodes[Hex(2, 0)].owner = 0
    return ReportNetwork(state, interval_ticks=10, hop_ticks=5)


def advance(network, ticks):
    for _ in range(ticks):
        network.state.tick += 1
        network.update()


class NetworkTests(unittest.TestCase):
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
