import unittest

from test_takeovers import border_match
from src.distrealms.multiplayer.client import MatchClient
from src.distrealms.multiplayer.server import LocalHost
from src.distrealms.world.hex import Hex


class SharedCompetitionTests(unittest.TestCase):
    def setUp(self):
        self.host = LocalHost(border_match(capture_cost=20))
        self.addCleanup(self.host.close)
        self.clients = []
        for _ in range(2):
            client = MatchClient(self.host.port)
            self.addCleanup(client.close)
            self.clients.append(client)
            self.host.poll(0)
            client.poll()
        self.step(100_000_000)

    def step(self, elapsed_ns):
        self.host.poll(elapsed_ns)
        for client in self.clients:
            client.poll()

    def test_conceal_inspect_and_reclaim_through_the_real_connection(self):
        first, second = self.clients
        target = Hex(0, 0)
        first.conceal(0, target)
        self.step(0)
        self.step(5_000_000_000)
        self.assertEqual(first.view.observations[target].owner, 0)
        self.assertEqual(second.view.observations[target].owner, 1)
        self.assertEqual(second.view.income, 3.5)
        self.assertEqual(second.view.task_capacity, 4)
        first.hide_expansion(0, target)
        self.step(0)
        self.step(3_000_000_000)
        self.assertEqual(first.view.reporting[target].mode, 'hide_expansion')
        self.assertEqual(second.view.reporting, {})
        self.assertIsNone(second.view.observations[Hex(-1, 0)].owner)
        first.maintain_cover(0, target)
        self.step(0)
        self.step(3_000_000_000)
        self.assertEqual(second.view.observations[Hex(-1, 0)].owner, 0)
        second.cross_check(1, target)
        self.step(0)
        self.step(500_000_000)
        self.assertEqual(second.view.inspections[target].owner, 0)
        self.assertNotIn(target, first.view.inspections)
        second.start_capture(1, target)
        self.step(0)
        self.step(5_000_000_000)
        self.assertEqual(self.host.match.state.nodes[target].owner, 1)
        self.assertIsNone(self.host.match.state.nodes[target].disguised_for)
        second.fortify(1, target)
        self.step(0)
        self.step(3_000_000_000)
        self.assertTrue(second.view.observations[target].fortified)

    def test_victory_reaches_both_players_and_disables_new_commands(self):
        first, second = self.clients
        for target in (Hex(0, 0), Hex(1, 0), Hex(2, 0)):
            first.start_capture(0, target)
            self.step(0)
            self.step(6_000_000_000)
        self.assertEqual(self.host.phase, 'finished')
        for client in (first, second):
            self.assertEqual(client.view.winner, 0)
            self.assertFalse(client.active)
            with self.assertRaisesRegex(ValueError, 'ended'):
                client.fortify(client.view.player_id, client.view.capital)
