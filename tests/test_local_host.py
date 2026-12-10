import socket
import unittest

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.multiplayer.channel import Channel
from src.distrealms.multiplayer.codec import read_view
from src.distrealms.multiplayer.server import LocalHost
from src.distrealms.world.generation import generate_world


class LocalHostTests(unittest.TestCase):
    def setUp(self):
        self.host = LocalHost(Match(generate_world(42), MatchRules(report_loss_percent=0, report_hop_ticks=5)))
        self.channels = []

    def tearDown(self):
        for channel in self.channels:
            channel.close()
        self.host.close()

    def connect(self):
        channel = Channel(socket.create_connection(('127.0.0.1', self.host.port), timeout=2))
        self.channels.append(channel)
        self.host.poll(0)
        return channel

    def test_host_waits_then_gives_each_connection_a_separate_view(self):
        first = self.connect()
        messages = first.receive()
        self.assertEqual(messages[0]['phase'], 'waiting')
        self.host.poll(5_000_000_000)
        self.assertEqual(self.host.match.state.tick, 0)
        second = self.connect()
        welcome = second.receive()[0]
        self.assertEqual(welcome['view']['player_id'], 1)
        self.assertNotIn('capitals', welcome['world'])
        self.host.poll(2_500_000_000)
        views = [read_view(channel.receive()[-1]['view']) for channel in (first, second)]
        self.assertEqual([view.player_id for view in views], [0, 1])
        self.assertEqual([view.tick for view in views], [25, 25])
        self.assertNotIn(views[1].capital, views[0].observations)

    def test_command_changes_the_single_host_match_and_duplicate_costs_once(self):
        first, second = self.connect(), self.connect()
        first.receive(); second.receive()
        self.host.poll(2_500_000_000)
        first.receive(); second.receive()
        target = next(p for p, o in self.host.match.view_for(0).observations.items() if o.owner is None)
        command = {'id': 1, 'action': 'capture', 'target': [target.q, target.r]}
        first.queue(command); first.queue(command); first.flush()
        self.host.poll(0)
        self.assertEqual(self.host.match.state.players[0].compute, 55 - self.host.match.rules.capture_cost)
        self.assertEqual(self.host.match.state.players[1].compute, 55)
        self.assertEqual(len(self.host.match.operations), 1)
        self.host.poll(4_500_000_000)
        self.assertEqual(self.host.match.state.nodes[target].owner, 0)
        self.assertEqual(read_view(second.receive()[-1]['view']).operations, ())

    def test_disconnect_stops_the_match_and_rejects_a_third_player(self):
        first, second = self.connect(), self.connect()
        first.receive(); second.receive()
        third = self.connect()
        self.assertEqual(third.receive()[0]['type'], 'error')
        first.close()
        self.host.poll(0)
        self.assertEqual(self.host.phase, 'ended')
        self.host.poll(0)
        self.assertEqual(second.receive()[-1]['type'], 'ended')
        before = self.host.match.state.tick
        self.host.poll(5_000_000_000)
        self.assertEqual(self.host.match.state.tick, before)
