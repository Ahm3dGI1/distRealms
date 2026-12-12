import unittest

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.multiplayer.client import MatchClient
from src.distrealms.multiplayer.server import LocalHost
from src.distrealms.world.generation import generate_world
from src.distrealms.world.hex import Hex
from tests.support import border_match


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.host = LocalHost(
            Match(generate_world(42), MatchRules(report_loss_percent=0, report_hop_ticks=5))
        )
        self.addCleanup(self.host.close)
        self.first = MatchClient(self.host.port)
        self.addCleanup(self.first.close)
        self.host.poll(0)
        self.first.poll()
        self.second = MatchClient(self.host.port)
        self.addCleanup(self.second.close)
        self.host.poll(0)
        self.first.poll()
        self.second.poll()

    def step(self, elapsed_ns):
        self.host.poll(elapsed_ns)
        self.first.poll()
        self.second.poll()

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
            self.assertEqual(client.view.income, 2.25)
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

    def test_clients_receive_defense_chance_and_a_delayed_blocked_capture_result(self):
        host = LocalHost(border_match(fortification_failure_percent=100))
        clients = []
        try:
            for _ in range(2):
                clients.append(MatchClient(host.port))
                host.poll(0)
            first, second = clients

            def step(elapsed_ns):
                host.poll(elapsed_ns)
                first.poll()
                second.poll()

            step(0)
            target = Hex(0, 0)
            self.assertEqual(first.view.fortification_failure_percent, 100)
            self.assertEqual(second.view.fortification_failure_percent, 100)
            second.fortify(1, target)
            step(0)
            first.start_capture(0, target)
            step(0)
            step(4_000_000_000)
            operation = first.view.operations[-1]
            self.assertEqual(operation.finishes_tick - operation.started_tick, 40)
            self.assertIsNone(operation.outcome)
            self.assertFalse(operation.confirmed)
            self.assertEqual(first.view.reserved_slots, 1)
            step(500_000_000)
            self.assertEqual(first.view.operations[-1].outcome, 'defended')
            self.assertTrue(first.view.operations[-1].confirmed)
            self.assertEqual(first.view.reserved_slots, 0)
            self.assertEqual(second.view.operations, ())
            self.assertEqual(host.match.state.nodes[target].owner, 1)
            self.assertTrue(host.match.state.nodes[target].fortified)
            self.assertIsNone(first.view.winner)
        finally:
            for client in clients:
                client.close()
            host.close()
