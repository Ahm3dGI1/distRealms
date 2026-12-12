import json
from dataclasses import asdict, replace

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def report_payload(report):
    data = asdict(report)
    data.pop('signature')
    return json.dumps(
        {'protocol': 'distrealms-report-v1', 'report': data}, sort_keys=True, separators=(',', ':')
    ).encode()


class ReportSecurity:
    def __init__(self, positions):
        self.private_keys = {position: Ed25519PrivateKey.generate() for position in positions}
        self.public_keys = {
            position: key.public_key() for position, key in self.private_keys.items()
        }
        self.sequences = {}

    def sign(self, report):
        key = self.private_keys[report.route[0]]
        return replace(report, signature=key.sign(report_payload(report)).hex())

    def verify(self, report):
        try:
            source = report.route[0]
            if any(observation.observer != source for _, observation in report.observations):
                return False
            if any(inspection.observer != source for inspection in report.inspections):
                return False
            self.public_keys[source].verify(bytes.fromhex(report.signature), report_payload(report))
        except (InvalidSignature, ValueError, KeyError, IndexError):
            return False
        return True

    def accept(self, report):
        if not self.verify(report):
            return 'invalid'
        stream = (
            tuple(c.operation_id for c in report.completions),
            tuple(i.target for i in report.inspections),
        )
        key = report.player_id, report.route[0], stream
        if report.id <= self.sequences.get(key, 0):
            return 'replay'
        self.sequences[key] = report.id
        return 'accepted'
