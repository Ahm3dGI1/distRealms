import json
import unittest

from src.distrealms.multiplayer.codec import read_view, view_data
from src.distrealms.world.hex import Hex
from tests.support import border_match, compromised_match


class ReportingPolicyTests(unittest.TestCase):
    def test_controls_wait_for_confirmation_and_are_private_to_the_attacker(self):
        match = border_match()
        match.conceal(0, Hex(0, 0))
        match.advance(4_000_000_000)
        self.assertEqual(match.view_for(0).reporting, {})
        match.advance(1_000_000_000)
        self.assertEqual(match.view_for(0).reporting[Hex(0, 0)].former_owner, 1)
        self.assertEqual(match.view_for(1).reporting, {})

    def test_hide_expansion_changes_only_this_sources_neighbor_claims(self):
        match = compromised_match()
        source, frontier = Hex(0, 0), Hex(-1, 0)
        match.hide_expansion(0, source)
        preview = match.view_for(0).reporting[source]
        self.assertEqual(preview.mode, 'hide_expansion')
        self.assertIsNone(dict(preview.claims)[frontier])
        self.assertEqual(dict(preview.claims)[source], 1)
        self.assertTrue(all(source.distance(target) <= 1 for target, _ in preview.claims))
        match.advance(3_000_000_000)
        defender, attacker = match.view_for(1), match.view_for(0)
        self.assertIsNone(defender.observations[frontier].owner)
        self.assertEqual(defender.observations[source].owner, 1)
        self.assertEqual(attacker.observations[frontier].owner, 0)
        false_report = next(
            r.report for r in reversed(defender.reports) if r.report.route[0] == source
        )
        self.assertTrue(match.network.security.verify(false_report))
        self.assertEqual(dict(false_report.observations)[frontier].observer, source)
        self.assertEqual(read_view(json.loads(json.dumps(view_data(attacker)))), attacker)

    def test_cover_restores_neighbor_claims_and_independent_check_can_expose_the_foothold(self):
        match = compromised_match()
        source, frontier = Hex(0, 0), Hex(-1, 0)
        match.hide_expansion(0, source)
        match.advance(3_000_000_000)
        match.cross_check(1, source)
        match.advance(500_000_000)
        self.assertEqual(match.view_for(1).inspections[source].owner, 0)
        self.assertEqual(match.view_for(1).observations[source].owner, 1)
        match.maintain_cover(0, source)
        match.advance(3_000_000_000)
        self.assertEqual(match.view_for(1).observations[frontier].owner, 0)
        self.assertEqual(match.view_for(1).inspections[source].owner, 0)

    def test_configuring_reports_does_not_rewrite_already_signed_messages(self):
        match = compromised_match()
        source = Hex(0, 0)
        pending = [
            report
            for _, _, packet in match.network.pending
            for report in packet.reports
            if report.player_id == 1 and report.route[0] == source
        ]
        self.assertTrue(pending)
        old = pending[0]
        claims = old.observations
        match.hide_expansion(0, source)
        self.assertEqual(old.observations, claims)
        self.assertTrue(match.network.security.verify(old))

    def test_foreign_or_invalid_policy_orders_are_rejected_without_charging(self):
        match = compromised_match()
        balances = [p.compute for p in match.state.players.values()]
        for player, target, mode in (
            (1, Hex(0, 0), 'hide_expansion'),
            (99, Hex(0, 0), 'cover'),
            (0, Hex(-1, 0), 'cover'),
            (0, Hex(0, 0), 'invent_capital'),
        ):
            with self.assertRaises(ValueError):
                match.set_reporting(player, target, mode)
        self.assertEqual([p.compute for p in match.state.players.values()], balances)

    def test_stale_controls_do_not_reveal_an_unreported_loss(self):
        match = compromised_match()
        node = match.state.nodes[Hex(0, 0)]
        node.owner, node.disguised_for = 1, None
        match.hide_expansion(0, Hex(0, 0))
        self.assertEqual(match.view_for(0).reporting[Hex(0, 0)].mode, 'hide_expansion')
        self.assertEqual(node.reporting_mode, 'cover')
