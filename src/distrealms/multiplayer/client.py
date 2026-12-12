import select
import socket
import time

from .channel import Channel
from .codec import VERSION, read_view, read_world


class MatchClient:
    def __init__(self, port):
        connection = socket.create_connection(('127.0.0.1', port), timeout=3)
        self.channel = Channel(connection)
        self.world = None
        self.view = None
        self.phase = 'connecting'
        self.error = ''
        self.notice = ''
        self.command_id = 0

    @property
    def active(self):
        return self.phase == 'playing' and not self.error

    def wait_ready(self, timeout=3):
        if self.world is not None and not self.error:
            return
        deadline = time.monotonic() + timeout
        while self.world is None and not self.error:
            self.poll()
            if self.world is not None:
                return
            if time.monotonic() >= deadline:
                self.error = 'The host did not send a match.'
                break
            if not self.error:
                select.select([self.channel.connection], [], [], 0.02)
        self.close()
        raise ConnectionError(self.error)

    def poll(self):
        if self.error:
            return
        try:
            for message in self.channel.receive():
                kind = message.get('type')
                if kind == 'welcome':
                    if message['version'] != VERSION or self.world is not None:
                        raise ValueError('Host and player versions do not match.')
                    self.world = read_world(message['world'])
                    self.view = read_view(message['view'])
                    self.phase = message['phase']
                elif kind == 'state':
                    view = read_view(message['view'])
                    if (
                        self.view is None
                        or view.player_id != self.view.player_id
                        or view.tick < self.view.tick
                    ):
                        raise ValueError('Invalid player snapshot.')
                    self.view, self.phase = view, message['phase']
                elif kind == 'result':
                    self.notice = '' if message['ok'] else message['error']
                elif kind in ('ended', 'error'):
                    self.error, self.phase = message['message'], 'ended'
            if not self.error:
                self.channel.flush()
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.error = f'Connection lost: {error}'
            self.phase = 'ended'
            self.close()

    def advance(self, elapsed_ns):
        self.poll()

    def view_for(self, player_id):
        if self.view is None or self.view.player_id != player_id:
            raise ValueError('This connection belongs to another player.')
        return self.view

    def _send(self, player_id, action, **values):
        self.view_for(player_id)
        if not self.active:
            if self.view.winner is not None:
                raise ValueError('The match has ended.')
            raise ValueError(self.error or 'Waiting for the other player.')
        self.command_id += 1
        try:
            self.channel.queue({'id': self.command_id, 'action': action, **values})
            self.channel.flush()
        except OSError as error:
            self.error, self.phase = f'Connection lost: {error}', 'ended'
            self.close()
            raise ValueError(self.error) from error

    def start_capture(self, player_id, target):
        self._send(player_id, 'capture', target=[target.q, target.r])

    def verify_operation(self, player_id, operation_id):
        self._send(player_id, 'verify', operation=operation_id)

    def fortify(self, player_id, target):
        self._send(player_id, 'fortify', target=[target.q, target.r])

    def conceal(self, player_id, target):
        self._send(player_id, 'conceal', target=[target.q, target.r])

    def cross_check(self, player_id, target):
        self._send(player_id, 'cross_check', target=[target.q, target.r])

    def maintain_cover(self, player_id, target):
        self._send(player_id, 'maintain_cover', target=[target.q, target.r])

    def hide_expansion(self, player_id, target):
        self._send(player_id, 'hide_expansion', target=[target.q, target.r])

    def close(self):
        self.channel.close()
