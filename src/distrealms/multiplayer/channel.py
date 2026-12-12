import json

MAX_MESSAGE = 1_048_576


class Channel:
    def __init__(self, connection):
        self.connection = connection
        connection.setblocking(False)
        self.incoming = bytearray()
        self.outgoing = bytearray()

    def queue(self, message):
        payload = json.dumps(message, separators=(',', ':'), allow_nan=False).encode() + b'\n'
        if len(payload) > MAX_MESSAGE or len(self.outgoing) + len(payload) > MAX_MESSAGE * 4:
            raise ConnectionError('Connection cannot keep up with the match.')
        self.outgoing.extend(payload)

    def flush(self):
        if not self.outgoing:
            return
        try:
            sent = self.connection.send(self.outgoing)
        except BlockingIOError:
            return
        if sent == 0:
            raise ConnectionError('Connection closed.')
        del self.outgoing[:sent]

    def receive(self):
        try:
            data = self.connection.recv(65_536)
        except BlockingIOError:
            data = None
        if data == b'':
            raise ConnectionError('Connection closed.')
        if data:
            self.incoming.extend(data)
        messages = []
        while b'\n' in self.incoming:
            boundary = self.incoming.index(b'\n')
            if boundary > MAX_MESSAGE:
                raise ConnectionError('Message too large.')
            message = json.loads(self.incoming[:boundary])
            del self.incoming[: boundary + 1]
            if not isinstance(message, dict):
                raise ValueError('Expected a message object.')
            messages.append(message)
        if len(self.incoming) > MAX_MESSAGE:
            raise ConnectionError('Message too large.')
        return messages

    def close(self):
        self.connection.close()
