import socket
import threading
import time

from .channel import Channel
from .codec import VERSION, public_world, view_data
from .commands import CommandSession


class LocalHost:
    def __init__(self, match, port=0):
        if len(match.state.players) != 2:
            raise ValueError('Shared testing needs exactly two players.')
        self.match = match
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.listener.bind(('127.0.0.1', port))
            self.listener.listen(4)
            self.listener.setblocking(False)
        except OSError:
            self.listener.close()
            raise
        self.port = self.listener.getsockname()[1]
        self.peers = {}
        self.started = False
        self.ended = False
        self.end_message = ''
        self.notified = set()
        self.stop_event = threading.Event()
        self.snapshot_ns = 0
        self.world_data = public_world(match.state.world)

    @property
    def phase(self):
        if self.ended:
            return 'ended'
        if self.match.state.winner is not None:
            return 'finished'
        return 'playing' if self.started else 'waiting'

    def _accept(self):
        while True:
            try:
                connection, _ = self.listener.accept()
            except BlockingIOError:
                return
            channel = Channel(connection)
            if self.started:
                try:
                    channel.queue(
                        {'type': 'error', 'message': 'This match already has two players.'}
                    )
                    channel.flush()
                except OSError:
                    pass
                finally:
                    channel.close()
                continue
            player = next(player for player in (0, 1) if player not in self.peers)
            self.peers[player] = channel, CommandSession(player)
            if len(self.peers) == 2:
                self.started = True
                self.snapshot_ns = 100_000_000
            channel.queue(
                {
                    'type': 'welcome',
                    'version': VERSION,
                    'world': self.world_data,
                    'phase': self.phase,
                    'view': view_data(self.match.view_for(player)),
                }
            )

    def _disconnect(self, player):
        channel, _ = self.peers.pop(player)
        channel.close()
        if self.started and not self.ended:
            self.ended = True
            self.end_message = f'Player {player + 1} left. Restart the shared test.'

    def poll(self, elapsed_ns):
        playing = self.phase == 'playing'
        self._accept()
        if playing:
            self.match.advance(elapsed_ns)
        self.snapshot_ns += elapsed_ns
        broadcast = self.snapshot_ns >= 100_000_000
        if broadcast:
            self.snapshot_ns %= 100_000_000
        for player, (channel, session) in list(self.peers.items()):
            try:
                if self.ended and player not in self.notified:
                    channel.queue({'type': 'ended', 'message': self.end_message})
                    self.notified.add(player)
                for command in channel.receive():
                    if self.phase == 'playing':
                        response = session.execute(self.match, command)
                    else:
                        response = {
                            'type': 'result',
                            'id': command.get('id'),
                            'ok': False,
                            'error': 'The match is not running.',
                        }
                    channel.queue(response)
                if broadcast and not self.ended:
                    channel.queue(
                        {
                            'type': 'state',
                            'phase': self.phase,
                            'view': view_data(self.match.view_for(player)),
                        }
                    )
                channel.flush()
            except (OSError, ValueError):
                self._disconnect(player)

    def serve(self):
        previous = time.monotonic_ns()
        try:
            while not self.stop_event.is_set():
                now = time.monotonic_ns()
                self.poll(now - previous)
                previous = now
                if self.started and not self.peers:
                    break
                time.sleep(0.01)
        finally:
            self.close()

    def close(self):
        self.stop_event.set()
        for channel, _ in self.peers.values():
            channel.close()
        self.peers.clear()
        self.listener.close()
