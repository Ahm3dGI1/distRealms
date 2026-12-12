import unittest

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.world.hex import Hex
from src.distrealms.world.model import Terrain, Tile, World


def make_match():
    return Match(
        World(7, 4, {Hex(q, 0): Tile(Terrain.GRASS) for q in range(5)}, (Hex(0, 0), Hex(4, 0))),
        MatchRules(report_loss_percent=0, report_hop_ticks=5),
    )


class PlayerViewTests(unittest.TestCase):
    def test_a_source_can_be_overdue_even_if_its_first_report_never_arrives(self):
        match = make_match()
        match.network.loss_percent = 100
        match.advance(7_900_000_000)
        self.assertFalse(match.view_for(0).source_overdue(Hex(0, 0)))
        match.advance(100_000_000)
        view = match.view_for(0)
        self.assertTrue(view.source_overdue(Hex(0, 0)))
        self.assertEqual(view.last_received, {})
        self.assertEqual(view.observations[Hex(0, 0)].owner, 0)
        view.source_expected_since.clear()
        self.assertEqual(match.view_for(0).source_expected_since, {Hex(0, 0): 0})

    def test_start_view_has_only_own_capital_and_resources(self):
        match = make_match()
        view = match.view_for(0)
        self.assertEqual(set(view.observations), {Hex(0, 0)})
        self.assertEqual(view.compute, 50)
        self.assertEqual(view.income, 2)
        self.assertEqual(view.task_capacity, 2)
        self.assertEqual(view.fortification_failure_percent, 30)
        self.assertEqual(view.reports, ())

    def test_received_frontier_reports_reveal_only_adjacent_nodes(self):
        match = make_match()
        match.advance(2_400_000_000)
        self.assertNotIn(Hex(1, 0), match.view_for(0).observations)
        match.advance(100_000_000)
        view = match.view_for(0)
        self.assertIsNone(view.observations[Hex(1, 0)].owner)
        self.assertNotIn(Hex(4, 0), view.observations)
        self.assertEqual(view.reports[0].received_tick, 25)
        self.assertEqual(view.compute, 55)

    def test_a_view_is_a_snapshot_not_a_reference_to_knowledge(self):
        match = make_match()
        old = match.view_for(0)
        old.observations.clear()
        self.assertIn(Hex(0, 0), match.view_for(0).observations)
        match.advance(3_000_000_000)
        self.assertEqual(old.compute, 50)
        self.assertEqual(old.reports, ())

    def test_source_receipts_are_private_snapshots(self):
        match = make_match()
        match.advance(2_500_000_000)
        view = match.view_for(0)
        self.assertEqual(view.last_received, {Hex(0, 0): 25})
        self.assertNotIn(Hex(4, 0), view.last_received)
        view.last_received.clear()
        self.assertEqual(match.view_for(0).last_received, {Hex(0, 0): 25})

    def test_report_delivery_is_independent_of_frame_rate(self):
        reference = make_match()
        reference.advance(5_000_000_000)
        match = make_match()
        boundaries = [i * 5_000_000_000 // 144 for i in range(145)]
        for start, end in zip(boundaries, boundaries[1:]):
            match.advance(end - start)
        self.assertEqual(match.view_for(0), reference.view_for(0))
        self.assertEqual(match.view_for(1), reference.view_for(1))

    def test_unknown_player_is_rejected(self):
        with self.assertRaises(ValueError):
            make_match().view_for(99)


if __name__ == '__main__':
    unittest.main()
