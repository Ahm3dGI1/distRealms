import unittest
from unittest.mock import patch

from src.distrealms.game.rules import MatchRules
from src.distrealms.game.solo import SoloMatch
from src.distrealms.world.generation import generate_world


class SoloTests(unittest.TestCase):
    def game(self):
        return SoloMatch(generate_world(42, 5), MatchRules(report_loss_percent=0))

    def test_only_the_opponent_is_controlled_and_receives_its_own_view(self):
        game = self.game()
        with patch.object(game.bot, 'decide', wraps=game.bot.decide) as decide:
            game.advance(30_000_000_000)
        self.assertTrue(decide.called)
        self.assertTrue(all(call.args[0].player_id == 1 for call in decide.call_args_list))
        self.assertTrue(game.operations)
        self.assertTrue(all(operation.player_id == 1 for operation in game.operations.values()))
        self.assertEqual(game.view_for(0).operations, ())
        self.assertGreater(sum(node.owner == 1 for node in game.state.nodes.values()), 1)

    def test_human_capture_uses_the_same_cost_and_confirmation_rules(self):
        game = self.game()
        game.advance(4_000_000_000)
        view = game.view_for(0)
        target = next(p for p, observation in view.observations.items() if observation.owner is None)
        operation = game.start_capture(0, target)
        self.assertEqual(game.state.players[0].compute, view.compute - game.rules.capture_cost)
        game.advance(4_000_000_000)
        self.assertEqual(game.state.nodes[target].owner, 0)
        self.assertFalse(game.operations[operation].confirmed)
        self.assertEqual(game.reserved_slots(0), 1)
        game.advance(2_000_000_000)
        self.assertTrue(game.operations[operation].confirmed)
        self.assertEqual(game.reserved_slots(0), 0)

    def test_pause_freezes_both_sides_without_accumulating_elapsed_time(self):
        game = self.game()
        game.advance(4_050_000_000)
        tick, balances = game.state.tick, [p.compute for p in game.state.players.values()]
        pending = game.frame_clock.pending_ns
        game.paused = True
        with patch.object(game.bot, 'decide') as decide:
            game.advance(60_000_000_000)
        decide.assert_not_called()
        self.assertEqual(game.state.tick, tick)
        self.assertEqual([p.compute for p in game.state.players.values()], balances)
        self.assertEqual(game.frame_clock.pending_ns, pending)
        game.paused = False
        game.advance(50_000_000)
        self.assertEqual(game.state.tick, tick + 1)

    def test_frame_rates_do_not_change_opponent_decisions(self):
        first, second = self.game(), self.game()
        first.advance(30_050_000_000)
        for _ in range(600):
            second.advance(50_000_000)
        second.advance(50_000_000)
        self.assertEqual(first.state, second.state)
        self.assertEqual(first.operations, second.operations)
        self.assertEqual(first.view_for(0), second.view_for(0))
        self.assertEqual(first.view_for(1), second.view_for(1))
        self.assertEqual(first.frame_clock.pending_ns, second.frame_clock.pending_ns)

    def test_restart_creates_a_fresh_bot_policy(self):
        first = self.game()
        first.advance(30_000_000_000)
        restarted = self.game()
        self.assertEqual(restarted.state.tick, 0)
        self.assertEqual(restarted.operations, {})
        self.assertEqual(restarted.bot.attempted, {})
        self.assertFalse(restarted.paused)

    def test_finished_match_does_not_run_more_bot_decisions(self):
        game = self.game()
        game.state.winner = 0
        with patch.object(game.bot, 'decide') as decide:
            game.advance(60_000_000_000)
        decide.assert_not_called()
        self.assertEqual(game.state.tick, 0)

    def test_mode_requires_exactly_two_players(self):
        with self.assertRaisesRegex(ValueError, 'exactly two'):
            SoloMatch(generate_world(42, 5, 3))
