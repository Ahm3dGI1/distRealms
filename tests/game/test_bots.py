import unittest
from dataclasses import replace
from fractions import Fraction
from unittest.mock import patch

from src.distrealms.game.bot import Bot
from src.distrealms.game.bot_match import BotMatch
from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.world.generation import generate_world
from src.distrealms.world.hex import Hex
from tests.support import border_match, compromised_match, missing_completion


class BotTests(unittest.TestCase):
    def test_concealment_remains_available_with_quarter_production(self):
        match = border_match(node_income=Fraction(1, 4))
        for position in (Hex(-2, 1), Hex(-1, 1)):
            match.state.nodes[position].owner = 0
        match.advance(2_000_000_000)
        view = match.view_for(0)
        view = replace(
            view,
            compute=view.capture_cost,
            observations={
                p: o for p, o in view.observations.items() if o.owner == 0 or p == Hex(0, 0)
            },
        )
        self.assertEqual(view.income, 2.75)
        bot = Bot(0, match.state.world.tiles, 42)
        with patch.object(bot.random, 'random', return_value=0):
            order = bot.decide(view)
        self.assertEqual((order.action, order.target), ('conceal', Hex(0, 0)))

    def test_missing_results_do_not_consume_every_decision_when_slots_are_free(self):
        match = missing_completion()
        view = match.view_for(0)
        view = replace(view, reserved_slots=0)
        bot = Bot(0, match.state.world.tiles, 42)
        self.assertEqual(bot.decide(view).action, 'verify')
        next_order = bot.decide(replace(view, tick=view.tick + 30))
        self.assertTrue(next_order is None or next_order.action != 'verify')

    def test_exploration_targets_only_reported_frontiers(self):
        world = generate_world(42, 5)
        match = Match(world, MatchRules(report_loss_percent=0, report_hop_ticks=5))
        match.advance(2_500_000_000)
        view = match.view_for(0)
        bot = Bot(0, world.tiles, 42)
        order = bot.decide(view)
        self.assertIsNotNone(order)
        self.assertIn(order.target, view.observations)
        self.assertNotEqual(order.target, world.capitals[1])
        self.assertTrue(
            any(
                view.observations.get(p) is not None and view.observations[p].owner == 0
                for p in order.target.neighbors()
            )
        )

    def test_a_known_footholds_siphoned_income_does_not_trigger_a_false_investigation(self):
        for siphon in (15, 50, 67):
            with self.subTest(siphon=siphon):
                match = compromised_match(siphon_percent=siphon)
                match.hide_expansion(0, Hex(0, 0))
                view = match.view_for(0)
                view = replace(
                    view,
                    compute=view.inspection_cost + view.capture_cost,
                    reserved_slots=view.task_capacity,
                )
                bot = Bot(
                    0,
                    match.state.world.tiles,
                    42,
                    node_income=match.rules.node_income,
                    siphon_percent=siphon,
                )
                self.assertIsNone(bot.decide(view))

    def test_unexplained_income_loss_still_triggers_an_independent_check(self):
        match = compromised_match()
        view = match.view_for(1)
        view = replace(
            view,
            compute=view.inspection_cost + view.capture_cost,
            reserved_slots=view.task_capacity,
        )
        bot = Bot(1, match.state.world.tiles, 42, node_income=match.rules.node_income)
        order = bot.decide(view)
        self.assertEqual((order.action, order.target), ('cross_check', Hex(0, 0)))

    def test_recovery_is_available_when_all_slots_are_reserved(self):
        match = border_match(capital_slots=1)
        match.start_capture(0, Hex(-1, 1))
        match.network.loss_percent = 100
        match.advance(12_000_000_000)
        view = match.view_for(0)
        view = replace(view, reserved_slots=view.task_capacity)
        order = Bot(0, match.state.world.tiles, 42).decide(view)
        self.assertEqual((order.action, order.operation_id), ('verify', 1))

    def test_decisions_only_depend_on_the_supplied_view_and_public_terrain(self):
        match = border_match()
        view = match.view_for(0)
        first = Bot(0, match.state.world.tiles, 42)
        second = Bot(0, match.state.world.tiles, 42)
        match.state.nodes[Hex(2, 0)].owner = 0
        self.assertEqual(first.decide(view), second.decide(view))
        self.assertIsNone(first.decide(replace(view, winner=1)))
        with self.assertRaises(ValueError):
            first.decide(match.view_for(1))

    def test_visible_adjacent_enemy_capital_is_prioritized(self):
        match = border_match()
        match.state.nodes[Hex(0, 0)].owner = 0
        match.state.nodes[Hex(1, 0)].owner = 0
        match.advance(3_000_000_000)
        bot = Bot(0, match.state.world.tiles, 42)
        order = bot.decide(match.view_for(0))
        self.assertEqual((order.action, order.target), ('capture', Hex(2, 0)))

    def test_paused_matches_do_not_advance_and_speed_is_simulation_speed(self):
        game = BotMatch(
            generate_world(42, 5), MatchRules(report_loss_percent=0, report_hop_ticks=5)
        )
        game.paused = True
        game.advance(10_000_000_000)
        self.assertEqual(game.match.state.tick, 0)
        game.paused = False
        game.speed = 4
        game.advance(1_000_000_000)
        self.assertEqual(game.match.state.tick, 40)

    def test_bot_game_is_independent_of_render_frame_rate(self):
        world = generate_world(42, 5)
        first, second = BotMatch(world), BotMatch(world)
        first.advance(30_000_000_000)
        for _ in range(300):
            second.advance(100_000_000)
        self.assertEqual(first.match.state, second.match.state)
        self.assertEqual(first.match.operations, second.match.operations)
        self.assertEqual(first.events, second.events)
        self.assertGreater(len(first.match.operations), 0)
