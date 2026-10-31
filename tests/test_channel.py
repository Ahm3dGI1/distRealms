import socket
import unittest

from src.distrealms.multiplayer.channel import Channel, MAX_MESSAGE


class ChannelTests(unittest.TestCase):
    def setUp(self):
        self.sender, receiver = socket.socketpair()
        self.channel = Channel(receiver)

    def tearDown(self):
        self.sender.close()
        self.channel.close()

    def test_fragmented_and_combined_messages_preserve_boundaries(self):
        self.sender.sendall(b'{"type":"sta')
        self.assertEqual(self.channel.receive(), [])
        self.sender.sendall(b'te"}\n{"id":2}\n')
        self.assertEqual(self.channel.receive(), [{'type': 'state'}, {'id': 2}])

    def test_outgoing_messages_are_json_and_disconnect_is_detected(self):
        self.channel.queue({'id': 1})
        self.channel.flush()
        self.assertEqual(self.sender.recv(100), b'{"id":1}\n')
        self.sender.close()
        with self.assertRaises(ConnectionError):
            self.channel.receive()

    def test_invalid_and_oversized_messages_are_rejected(self):
        self.sender.sendall(b'[]\n')
        with self.assertRaises(ValueError):
            self.channel.receive()
        with self.assertRaises(ConnectionError):
            self.channel.queue({'text': 'x' * MAX_MESSAGE})
