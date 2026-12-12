import unittest

from src.distrealms.world.generation import generate_world
from src.distrealms.world.hex import Hex, hexagon
from src.distrealms.world.model import Biome, Terrain


class WorldTests(unittest.TestCase):
    def test_two_player_starts_have_a_fixed_hex_gap_for_each_map_size(self):
        for radius, expected_gap in ((5, 7), (9, 13), (15, 22)):
            positions = set()
            for seed in range(16):
                world = generate_world(seed, radius)
                first, second = world.capitals
                self.assertEqual(first.distance(second), expected_gap)
                self.assertGreaterEqual(world.distances_from(first)[second], expected_gap)
                positions.add(world.capitals)
            self.assertGreater(len(positions), 1)

    def test_hex_geometry(self):
        self.assertEqual(len(hexagon(9)), 271)
        origin = Hex(0, 0)
        self.assertEqual(len(set(origin.neighbors())), 6)
        for neighbor in origin.neighbors():
            self.assertEqual(origin.distance(neighbor), 1)
            self.assertIn(origin, neighbor.neighbors())
        self.assertTrue(all(origin.distance(position) <= 9 for position in hexagon(9)))

    def test_seed_reproduces_terrain_and_capitals(self):
        first, second = generate_world(42), generate_world(42)
        self.assertEqual(first, second)
        self.assertNotEqual(first.tiles, generate_world(43).tiles)

    def test_world_uses_only_the_grass_biome_with_varied_terrain(self):
        for seed in (7, 42, 565027):
            world = generate_world(seed)
            self.assertEqual({tile.biome for tile in world.tiles.values()}, {Biome.TEMPERATE})
            self.assertEqual({tile.terrain for tile in world.tiles.values()}, set(Terrain))

    def test_starts_and_land_connectivity_across_maps(self):
        for radius, players in ((5, 2), (5, 4), (9, 2), (9, 4), (15, 4)):
            for seed in range(12):
                with self.subTest(radius=radius, players=players, seed=seed):
                    world = generate_world(seed, radius, players)
                    self.assertEqual(len(world.capitals), players)
                    self.assertEqual(len(set(world.capitals)), players)
                    land = {
                        position for position, tile in world.tiles.items() if tile.terrain.passable
                    }
                    self.assertEqual(set(world.distances_from(world.capitals[0])), land)
                    self.assertGreaterEqual(len(land), len(world.tiles) * 0.55)
                    spaces = []
                    for capital in world.capitals:
                        self.assertEqual(world.tiles[capital].terrain, Terrain.GRASS)
                        spaces.append(len(world.distances_from(capital, limit=2)) - 1)
                        for other in world.capitals:
                            if other != capital:
                                self.assertGreaterEqual(
                                    world.distances_from(capital)[other], radius
                                )
                    self.assertGreaterEqual(min(spaces), 10)
                    self.assertLessEqual(max(spaces) - min(spaces), 3)

    def test_bad_settings_are_rejected(self):
        for radius, players in ((4, 2), (21, 2), (9, 1), (9, 5)):
            with self.subTest(radius=radius, players=players):
                with self.assertRaises(ValueError):
                    generate_world(1, radius, players)

    def test_water_cannot_be_used_as_a_path_origin(self):
        world = generate_world(42)
        water = next(
            position for position, tile in world.tiles.items() if tile.terrain == Terrain.WATER
        )
        self.assertEqual(world.distances_from(water), {})


if __name__ == '__main__':
    unittest.main()
