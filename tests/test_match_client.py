import unittest

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.multiplayer.client import MatchClient
from src.distrealms.multiplayer.server import LocalHost
from src.distrealms.world.generation import generate_world


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.host = LocalHost(Match(generate_world(42), MatchRules(report_loss_percent=0, report_hop_ticks=5)))
        self.first = MatchClient(self.host.port)
        self.host.poll(0)
        self.first.poll()
        self.second = MatchClient(self.host.port)
        self.host.poll(0)
        self.first.poll(); self.second.poll()

    def tearDown(self):
        self.first.close(); self.second.close(); self.host.close()

    def step(self, elapsed_ns):
        self.host.poll(elapsed_ns)
        self.first.poll(); self.second.poll()

    def test_both_players_act_in_the_same_match_and_clients_do_not_run_the_clock(self):
        self.step(2_500_000_000)
        for client in (self.first, self.second):
            player = client.view.player_id
            target = next(p for p, o in client.view.observations.items() if o.owner is None)
            client.start_capture(player, target)
        self.step(0)
        self.step(4_500_000_000)
        self.assertEqual(len(self.host.match.operations), 2)
        for client in (self.first, self.second):
            self.assertTrue(client.view.operations[0].confirmed)
            self.assertEqual(len(client.view.operations), 1)
            self.assertEqual(client.view.income, 3)
        before = self.first.view.tick
        self.first.advance(50_000_000_000)
        self.assertEqual(self.first.view.tick, before)

    def test_foreign_commands_are_rejected_and_disconnect_disables_actions(self):
        with self.assertRaises(ValueError):
            self.first.view_for(1)
        self.second.close()
        self.step(0)
        self.step(0)
        self.assertFalse(self.first.active)
        self.assertIn('Player 2 left', self.first.error)
        with self.assertRaises(ValueError):
            self.first.verify_operation(0, 1)

    def test_lost_simulated_completion_can_be_recovered_over_a_reliable_real_connection(self):
        self.step(2_500_000_000)
        target = next(p for p, o in self.first.view.observations.items() if o.owner is None)
        self.first.start_capture(0, target)
        self.step(0)
        self.host.match.network.loss_percent = 100
        self.step(12_000_000_000)
        self.assertTrue(self.first.view.operations[0].overdue(self.first.view.tick))
        self.assertEqual(self.first.view.reserved_slots, 1)
        self.host.match.network.loss_percent = 0
        self.first.verify_operation(0, 1)
        self.step(0)
        self.step(500_000_000)
        self.assertTrue(self.first.view.operations[0].confirmed)
        self.assertEqual(self.first.view.reserved_slots, 0)
