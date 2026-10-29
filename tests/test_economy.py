import unittest

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.world.hex import Hex, hexagon
from src.distrealms.world.model import Terrain, Tile, World


def make_match(rules=None):
    world = World(7, 1, {p: Tile(Terrain.GRASS) for p in hexagon(1)},
                  (Hex(-1, 0), Hex(1, 0)))
    return Match(world, rules)


class EconomyTests(unittest.TestCase):
    def test_capitals_produce_income_without_expansion(self):
        match = make_match()
        match.advance(3_000_000_000)
        self.assertEqual([p.compute for p in match.state.players.values()], [56, 56])
        self.assertEqual(match.state.tick, 30)

    def test_income_and_capacity_follow_current_ownership(self):
        match = make_match()
        node = match.state.nodes[Hex(0, 0)]
        node.owner = 0
        self.assertEqual(match.task_capacity(0), 3)
        self.assertEqual(match.income_per_second(0), 3)
        match.advance(1_000_000_000)
        node.owner = 1
        match.advance(1_000_000_000)
        self.assertEqual([p.compute for p in match.state.players.values()], [55, 55])
        self.assertEqual(match.task_capacity(0), 2)
        self.assertEqual(match.task_capacity(1), 3)

    def test_fractional_income_survives_owner_changes(self):
        match = make_match()
        node = match.state.nodes[Hex(0, 0)]
        node.owner = 0
        match.advance(300_000_000)
        self.assertEqual(match.state.players[0].compute, 50)
        node.owner = 1
        match.advance(100_000_000)
        self.assertEqual(match.state.players[0].compute, 51)
        self.assertEqual(match.state.players[0].income_remainder, 1)

    def test_different_frame_rates_produce_identical_match_state(self):
        reference = make_match()
        reference.advance(3_250_000_000)
        for frames in (30, 60, 144):
            match = make_match()
            boundaries = [i * 3_250_000_000 // frames for i in range(frames + 1)]
            for start, end in zip(boundaries, boundaries[1:]):
                match.advance(end - start)
            with self.subTest(frames=frames):
                self.assertEqual(match.state, reference.state)
                self.assertEqual(match.clock.pending_ns, reference.clock.pending_ns)

    def test_production_values_are_configurable(self):
        match = make_match(MatchRules(starting_compute=20, capital_income=5, capital_slots=3))
        match.advance(1_000_000_000)
        self.assertEqual(match.state.players[0].compute, 25)
        self.assertEqual(match.task_capacity(0), 3)

    def test_spending_is_atomic_and_does_not_touch_another_player(self):
        match = make_match()
        self.assertFalse(match.spend_compute(0, 51))
        self.assertEqual(match.state.players[0].compute, 50)
        self.assertTrue(match.spend_compute(0, 50))
        self.assertEqual(match.state.players[0].compute, 0)
        self.assertEqual(match.state.players[1].compute, 50)
        self.assertFalse(match.spend_compute(0, 1))
        match.advance(500_000_000)
        self.assertTrue(match.spend_compute(0, 1))
        self.assertEqual(match.state.players[0].compute, 0)

    def test_spending_does_not_discard_partial_income(self):
        match = make_match()
        match.advance(400_000_000)
        self.assertTrue(match.spend_compute(0, 50))
        match.advance(100_000_000)
        self.assertEqual(match.state.players[0].compute, 1)

    def test_invalid_spending_leaves_balances_unchanged(self):
        match = make_match()
        for amount in (-1, 0, 0.5, True):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                match.spend_compute(0, amount)
        with self.assertRaises(ValueError):
            match.spend_compute(99, 1)
        self.assertEqual([p.compute for p in match.state.players.values()], [50, 50])

    def test_invalid_rules_and_unknown_players_are_rejected(self):
        for rules in ({"node_income": -1}, {"capital_income": 0}, {"node_slots": 0},
                      {"starting_compute": 0.5}, {"node_income": True}):
            with self.subTest(rules=rules), self.assertRaises(ValueError):
                MatchRules(**rules)
        match = make_match()
        for query in (match.income_per_second, match.task_capacity):
            with self.assertRaises(ValueError):
                query(99)


if __name__ == "__main__":
    unittest.main()
