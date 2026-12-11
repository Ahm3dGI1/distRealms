import json
import unittest

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.multiplayer.codec import public_world, read_world, read_view, view_data
from src.distrealms.multiplayer.commands import CommandSession
from src.distrealms.world.generation import generate_world
from src.distrealms.world.hex import Hex


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.match = Match(generate_world(42), MatchRules(report_loss_percent=0, report_hop_ticks=5))
        self.match.advance(2_500_000_000)

    def test_public_map_has_no_seed_or_capital_locations(self):
        data = public_world(self.match.state.world)
        self.assertEqual(set(data), {'radius', 'tiles'})
        world = read_world(json.loads(json.dumps(data)))
        self.assertEqual(world.tiles, self.match.state.world.tiles)
        self.assertEqual(world.capitals, ())

    def test_player_snapshots_round_trip_without_other_players_operations(self):
        target = next(p for p, o in self.match.view_for(0).observations.items() if o.owner is None)
        self.match.start_capture(0, target)
        for elapsed in (0, 4_500_000_000):
            self.match.advance(elapsed)
            for player in (0, 1):
                view = self.match.view_for(player)
                restored = read_view(json.loads(json.dumps(view_data(view))))
                self.assertEqual(restored, view)
            self.assertEqual(view_data(self.match.view_for(1))['operations'], [])

    def test_defense_chance_and_blocked_capture_round_trip_through_reports_and_operations(self):
        from test_takeovers import border_match
        match = border_match(fortification_failure_percent=100)
        target = Hex(0, 0)
        match.fortify(1, target)
        match.start_capture(0, target)
        match.advance(4_500_000_000)
        view = match.view_for(0)
        restored = read_view(json.loads(json.dumps(view_data(view))))
        self.assertEqual(restored, view)
        self.assertEqual(restored.fortification_failure_percent, 100)
        self.assertEqual(restored.operations[-1].outcome, 'defended')
        self.assertTrue(any(c.outcome == 'defended' for r in restored.reports for c in r.report.completions))
        self.assertEqual(match.view_for(1).operations, ())

    def test_invalid_fortification_percentages_are_rejected_in_snapshots(self):
        data = view_data(self.match.view_for(0))
        for value in (True, -1, 101, 30.0, '30'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                read_view(data | {'fortification_failure_percent': value})

    def test_capture_outcomes_are_validated_in_snapshots(self):
        target = next(p for p, o in self.match.view_for(0).observations.items() if o.owner is None)
        self.match.start_capture(0, target)
        self.match.advance(4_500_000_000)
        data = view_data(self.match.view_for(0))
        data['operations'][0]['outcome'] = 'defended'
        result = next(report for report in data['reports'] if report['completions'])
        result['completions'][0][-1] = 'defended'
        restored = read_view(data)
        self.assertEqual(restored.operations[0].outcome, 'defended')
        self.assertTrue(any(c.outcome == 'defended' for r in restored.reports for c in r.report.completions))
        data = view_data(self.match.view_for(0))
        data['operations'][0]['outcome'] = 'mystery'
        with self.assertRaises(ValueError):
            read_view(data)
        data = view_data(self.match.view_for(0))
        result = next(report for report in data['reports'] if report['completions'])
        result['completions'][0][-1] = 'mystery'
        with self.assertRaises(ValueError):
            read_view(data)

    def test_repeated_command_is_charged_once_and_player_binding_cannot_be_overridden(self):
        session = CommandSession(0)
        target = next(p for p, o in self.match.view_for(0).observations.items() if o.owner is None)
        command = {'id': 1, 'action': 'capture', 'target': [target.q, target.r]}
        response = session.execute(self.match, command)
        balance = self.match.state.players[0].compute
        self.assertTrue(response['ok'])
        self.assertEqual(session.execute(self.match, command), response)
        self.assertEqual(self.match.state.players[0].compute, balance)
        self.assertFalse(session.execute(self.match, command | {'id': 2, 'player_id': 1})['ok'])
        self.assertEqual(len(self.match.operations), 1)

    def test_malformed_commands_do_not_modify_the_match(self):
        session = CommandSession(0)
        for command in ([], {'id': True}, {'id': 1, 'action': 'capture', 'target': [True, 0]},
                        {'id': 2, 'action': 'verify', 'operation': True},
                        {'id': 3, 'action': 'restart'}, {'id': 4, 'action': 'capture', 'target': [99, 99]}):
            self.assertFalse(session.execute(self.match, command)['ok'])
        self.assertEqual(self.match.state.players[0].compute, 55)
        self.assertEqual(self.match.operations, {})
