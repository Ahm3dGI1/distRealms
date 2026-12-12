from ..world.hex import Hex


class CommandSession:
    def __init__(self, player_id):
        self.player_id = player_id
        self.last_command = None
        self.last_response = None

    def execute(self, match, command):
        if not isinstance(command, dict) or type(command.get('id')) is not int or command['id'] < 1:
            return {'type': 'result', 'id': None, 'ok': False, 'error': 'Invalid command ID.'}
        if self.last_command is not None and command['id'] <= self.last_command['id']:
            if command == self.last_command:
                return self.last_response
            return {
                'type': 'result',
                'id': command['id'],
                'ok': False,
                'error': 'Command ID already used.',
            }
        response = {'type': 'result', 'id': command['id'], 'ok': False}
        try:
            action = command.get('action')
            if action in (
                'capture',
                'conceal',
                'fortify',
                'cross_check',
                'maintain_cover',
                'hide_expansion',
            ) and set(command) == {'id', 'action', 'target'}:
                target = command['target']
                if (
                    not isinstance(target, list)
                    or len(target) != 2
                    or any(type(n) is not int for n in target)
                ):
                    raise ValueError('Invalid target coordinates.')
                if action == 'capture':
                    match.start_capture(self.player_id, Hex(*target))
                else:
                    getattr(match, action)(self.player_id, Hex(*target))
            elif action == 'verify' and set(command) == {'id', 'action', 'operation'}:
                if type(command['operation']) is not int or command['operation'] < 1:
                    raise ValueError('Invalid operation ID.')
                match.verify_operation(self.player_id, command['operation'])
            else:
                raise ValueError('Unknown command or unexpected fields.')
            response['ok'] = True
        except ValueError as error:
            response['error'] = str(error)
        self.last_command, self.last_response = command.copy(), response
        return response
