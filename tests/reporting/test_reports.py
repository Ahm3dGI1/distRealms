import unittest

from src.distrealms.game.reports import Completion, Observation, PlayerKnowledge, Report
from src.distrealms.world.hex import Hex


class KnowledgeTests(unittest.TestCase):
    def test_neighbor_updates_do_not_reset_an_owned_sources_first_report_timeout(self):
        knowledge = PlayerKnowledge()
        node = Hex(1, 0)
        for number in (1, 2):
            report = Report(
                number, 0, (Hex(0, 0),), ((node, Observation(0, Hex(0, 0), number * 20)),)
            )
            knowledge.receive(report, number * 20 + 5)
        self.assertEqual(knowledge.source_expected_since[node], 25)
        self.assertNotIn(node, knowledge.last_received)

    def test_source_receipts_outlive_the_log_and_duplicates_do_not_refresh_them(self):
        knowledge = PlayerKnowledge()
        source = Hex(1, 0)
        report = Report(1, 0, (source, Hex(0, 0)), ())
        knowledge.receive(report, 5)
        for number in range(2, 12):
            knowledge.receive(Report(number, 0, (Hex(0, 0),), ()), number * 5)
        knowledge.receive(report, 70)
        self.assertEqual(len(knowledge.reports), 8)
        self.assertEqual(knowledge.last_received[source], 5)
        self.assertEqual(knowledge.last_received[Hex(0, 0)], 55)

    def test_completion_is_recorded_once_even_in_a_new_report(self):
        knowledge = PlayerKnowledge()
        result = Completion(7, Hex(1, 0), 'captured')
        report = Report(1, 0, (Hex(0, 0),), (), (result,))
        knowledge.receive(report, 5)
        knowledge.receive(report, 10)
        knowledge.receive(Report(2, 0, (Hex(0, 0),), (), (result,)), 15)
        self.assertEqual(knowledge.completions, {7: result})
        self.assertEqual(len(knowledge.reports), 2)

    def test_unknown_and_reported_neutral_are_distinct(self):
        knowledge = PlayerKnowledge()
        position = Hex(1, 0)
        self.assertNotIn(position, knowledge.observations)
        report = Report(1, 0, (Hex(0, 0),), ((position, Observation(None, Hex(0, 0), 10)),))
        knowledge.receive(report, 15)
        self.assertIsNone(knowledge.observations[position].owner)
        self.assertEqual(knowledge.reports[0].received_tick, 15)

    def test_duplicate_and_old_reports_do_not_replace_newer_observations(self):
        knowledge = PlayerKnowledge()
        position = Hex(1, 0)
        old = Report(1, 0, (Hex(0, 0),), ((position, Observation(None, Hex(0, 0), 10)),))
        new = Report(2, 0, (Hex(0, 0),), ((position, Observation(1, Hex(0, 0), 20)),))
        knowledge.receive(new, 25)
        knowledge.receive(old, 30)
        knowledge.receive(new, 35)
        self.assertEqual(knowledge.observations[position].owner, 1)
        self.assertEqual(len(knowledge.reports), 2)

    def test_players_do_not_share_observations(self):
        first, second = PlayerKnowledge(), PlayerKnowledge()
        first.receive(Report(1, 0, (Hex(0, 0),), ((Hex(1, 0), Observation(1, Hex(0, 0), 10)),)), 15)
        self.assertNotIn(Hex(1, 0), second.observations)


if __name__ == '__main__':
    unittest.main()
