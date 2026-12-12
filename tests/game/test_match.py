import unittest

from src.distrealms.game.state import MatchState
from src.distrealms.world.hex import Hex, hexagon
from src.distrealms.world.model import Terrain, Tile, World


def make_world():
    return World(
        seed=7,
        radius=1,
        tiles={position: Tile(Terrain.GRASS) for position in hexagon(1)},
        capitals=(Hex(-1, 0), Hex(1, 0)),
    )


class MatchStateTests(unittest.TestCase):
    def test_capitals_start_owned_and_other_nodes_are_neutral(self):
        state = MatchState.from_world(make_world())
        self.assertEqual(set(state.players), {0, 1})
        self.assertEqual(state.nodes[Hex(-1, 0)].owner, 0)
        self.assertEqual(state.nodes[Hex(-1, 0)].capital_for, 0)
        self.assertEqual(state.nodes[Hex(1, 0)].owner, 1)
        self.assertIsNone(state.nodes[Hex(0, 0)].owner)

    def test_ownership_is_separate_from_terrain_and_other_matches(self):
        world = make_world()
        world.tiles[Hex(0, 1)] = Tile(Terrain.WATER)
        first = MatchState.from_world(world)
        second = MatchState.from_world(world)
        first.nodes[Hex(0, 0)].owner = 0
        self.assertNotIn(Hex(0, 1), first.nodes)
        self.assertIsNone(second.nodes[Hex(0, 0)].owner)
        self.assertEqual(world.tiles[Hex(0, 0)], Tile(Terrain.GRASS))

    def test_invalid_capital_positions_are_rejected(self):
        for capitals in ((), (Hex(0, 0),), (Hex(0, 0), Hex(0, 0)), (Hex(-1, 0), Hex(8, 0))):
            world = make_world()
            world.capitals = capitals
            with self.subTest(capitals=capitals), self.assertRaises(ValueError):
                MatchState.from_world(world)


if __name__ == '__main__':
    unittest.main()
