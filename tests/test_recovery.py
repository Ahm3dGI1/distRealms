import unittest

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.world.hex import Hex, hexagon
from src.distrealms.world.model import Terrain, Tile, World


def missing_completion(failed=False):
    world = World(7, 3, {position: Tile(Terrain.GRASS) for position in hexagon(3)},
                  (Hex(-2, 0), Hex(2, 0)))
    match = Match(world, MatchRules(report_loss_percent=0, report_hop_ticks=5, capital_slots=1, node_income=1))
    match.advance(2_500_000_000)
    match.start_capture(0, Hex(-1, 0))
    if failed:
        match.state.nodes[Hex(-1, 0)].owner = 1
    match.network.loss_percent = 100
    match.advance(12_000_000_000)
    return match


class RecoveryTests(unittest.TestCase):
    def test_a_running_capture_cannot_be_verified_early(self):
        match = missing_completion()
        match.network.loss_percent = 0
        match.advance(3_000_000_000)
        target = next(position for position, observation in match.view_for(0).observations.items()
                      if observation.owner is None and position.distance(Hex(-1, 0)) == 1)
        operation = match.start_capture(0, target)
        balance = match.state.players[0].compute
        with self.assertRaisesRegex(ValueError, "overdue"):
            match.verify_operation(0, operation)
        self.assertEqual(match.state.players[0].compute, balance)
        self.assertIsNone(match.operations[operation].verification_started_tick)

    def test_a_paid_check_returns_the_existing_result_after_network_delay(self):
        match = missing_completion()
        match.network.loss_percent = 0
        balance = match.state.players[0].compute
        match.verify_operation(0, 1)
        self.assertEqual(match.state.players[0].compute, balance - 5)
        self.assertEqual(len(match.operations), 1)
        self.assertEqual(match.reserved_slots(0), 1)
        self.assertTrue(match.view_for(0).operations[0].verification_pending(match.state.tick))
        match.advance(400_000_000)
        self.assertFalse(match.view_for(0).operations[0].confirmed)
        match.advance(100_000_000)
        self.assertTrue(match.view_for(0).operations[0].confirmed)
        self.assertEqual(match.view_for(0).operations[0].outcome, "captured")
        self.assertEqual(match.reserved_slots(0), 0)
        self.assertEqual(match.income_per_second(0), 3)

    def test_verification_needs_no_free_task_slot_and_can_confirm_failure(self):
        match = missing_completion(failed=True)
        self.assertEqual(match.task_capacity(0) - match.reserved_slots(0), 0)
        match.network.loss_percent = 0
        match.verify_operation(0, 1)
        match.advance(500_000_000)
        self.assertEqual(match.view_for(0).operations[0].outcome, "unavailable")
        self.assertEqual(match.reserved_slots(0), 0)
        self.assertEqual(match.state.nodes[Hex(-1, 0)].owner, 1)

    def test_a_lost_status_reply_keeps_the_slot_and_allows_a_deliberate_retry(self):
        match = missing_completion()
        match.verify_operation(0, 1)
        balance = match.state.players[0].compute
        with self.assertRaisesRegex(ValueError, "already in progress"):
            match.verify_operation(0, 1)
        self.assertEqual(match.state.players[0].compute, balance)
        match.advance(8_000_000_000)
        operation = match.view_for(0).operations[0]
        self.assertFalse(operation.verification_pending(match.state.tick))
        self.assertTrue(operation.overdue(match.state.tick))
        self.assertIsNone(operation.outcome)
        self.assertEqual(match.reserved_slots(0), 1)
        match.network.loss_percent = 0
        match.verify_operation(0, 1)
        match.advance(500_000_000)
        self.assertTrue(match.view_for(0).operations[0].confirmed)

    def test_no_route_stays_uncertain_instead_of_using_authoritative_results(self):
        match = missing_completion()
        match.state.nodes[match.operations[1].source].owner = 1
        match.network.loss_percent = 0
        match.verify_operation(0, 1)
        match.advance(8_000_000_000)
        operation = match.view_for(0).operations[0]
        self.assertFalse(operation.confirmed)
        self.assertIsNone(operation.outcome)
        self.assertEqual(match.reserved_slots(0), 1)

    def test_unaffordable_or_invalid_checks_do_not_charge_or_start(self):
        match = missing_completion()
        match.spend_compute(0, match.state.players[0].compute)
        for player, operation in ((1, 1), (99, 1), (0, 99), (0, 1)):
            with self.subTest(player=player, operation=operation), self.assertRaises(ValueError):
                match.verify_operation(player, operation)
        self.assertEqual(match.state.players[0].compute, 0)
        self.assertIsNone(match.operations[1].verification_started_tick)
        match.advance(3_000_000_000)
        match.network.loss_percent = 0
        match.verify_operation(0, 1)
        match.advance(500_000_000)
        self.assertTrue(match.operations[1].confirmed)

    def test_late_original_and_check_reply_do_not_apply_completion_twice(self):
        match = missing_completion()
        match.network.loss_percent = 0
        operation = match.operations[1]
        match.network.send_completion(0, operation.source, operation.completion)
        match.verify_operation(0, 1)
        match.advance(500_000_000)
        self.assertEqual(match.reserved_slots(0), 0)
        self.assertEqual(len(match.network.knowledge[0].completions), 1)
        balance = match.state.players[0].compute
        with self.assertRaisesRegex(ValueError, "already confirmed"):
            match.verify_operation(0, 1)
        self.assertEqual(match.state.players[0].compute, balance)


if __name__ == '__main__':
    unittest.main()
