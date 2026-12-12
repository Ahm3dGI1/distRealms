import unittest

from src.distrealms.game.match import Match
from src.distrealms.game.reports import Observation
from src.distrealms.game.rules import MatchRules
from src.distrealms.view.terrain import reported_connections
from src.distrealms.world.hex import Hex, hexagon
from src.distrealms.world.model import Terrain, Tile, World


class ConnectionTests(unittest.TestCase):
    def test_connections_cover_all_six_directions_with_matching_halves(self):
        origin = Hex(0, 0)
        observations = {position: Observation(0, origin, 0) for position in hexagon(1)}
        connections = reported_connections(observations)
        self.assertEqual(connections[origin], tuple(range(6)))
        for direction, neighbor in enumerate(origin.neighbors()):
            self.assertIn((direction + 3) % 6, connections[neighbor])

    def test_unknown_neutral_and_opposing_nodes_do_not_create_links(self):
        self.assertEqual(reported_connections(None), {})
        for owner in (None, 1):
            observations = {
                Hex(0, 0): Observation(0, Hex(0, 0), 0),
                Hex(1, 0): Observation(owner, Hex(0, 0), 0),
            }
            self.assertEqual(reported_connections(observations), {})

    def test_capture_links_wait_for_a_report_and_ignore_unreported_world_truth(self):
        world = World(
            7,
            3,
            {position: Tile(Terrain.GRASS) for position in hexagon(3)},
            (Hex(-2, 0), Hex(2, 0)),
        )
        match = Match(world, MatchRules(report_loss_percent=0, report_hop_ticks=5))
        match.advance(2_500_000_000)
        match.start_capture(0, Hex(-1, 0))
        match.advance(4_000_000_000)
        self.assertEqual(match.state.nodes[Hex(-1, 0)].owner, 0)
        self.assertEqual(reported_connections(match.view_for(0).observations), {})
        match.advance(500_000_000)
        before = reported_connections(match.view_for(0).observations)
        self.assertIn(Hex(-1, 0), before)
        match.state.nodes[Hex(-1, 0)].owner = 1
        self.assertEqual(reported_connections(match.view_for(0).observations), before)
        match.advance(2_500_000_000)
        self.assertEqual(reported_connections(match.view_for(0).observations), {})


if __name__ == '__main__':
    unittest.main()
