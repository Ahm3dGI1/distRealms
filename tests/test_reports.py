import unittest

from src.distrealms.game.reports import Completion, Observation, PlayerKnowledge, Report
from src.distrealms.world.hex import Hex


class KnowledgeTests(unittest.TestCase):
    def test_completion_is_recorded_once_even_in_a_new_report(self):
        knowledge = PlayerKnowledge()
        result = Completion(7, Hex(1, 0), "captured")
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
        first.receive(Report(1, 0, (Hex(0, 0),), (
            (Hex(1, 0), Observation(1, Hex(0, 0), 10)),
        )), 15)
        self.assertNotIn(Hex(1, 0), second.observations)


if __name__ == "__main__":
    unittest.main()
