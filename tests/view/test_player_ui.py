import os
import unittest
from dataclasses import replace
from unittest.mock import patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from src.distrealms.game.match import Match
from src.distrealms.game.rules import MatchRules
from src.distrealms.multiplayer.codec import public_world, read_world
from src.distrealms.view.camera import TILE_HEIGHT, tile_center
from src.distrealms.view.player import PlayerViewer
from src.distrealms.view.theme import PAPER
from src.distrealms.view.viewer import WorldViewer
from src.distrealms.world.hex import Hex
from src.distrealms.world.model import Terrain, Tile, World
from tests.support import border_match, compromised_match


class PlayerUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((1000, 820))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.world = World(
            7, 4, {Hex(q, 0): Tile(Terrain.GRASS) for q in range(5)}, (Hex(0, 0), Hex(4, 0))
        )
        self.match = Match(self.world, MatchRules(report_loss_percent=0, report_hop_ticks=5))
        self.viewer = PlayerViewer(self.screen, self.world, self.match.view_for(0))

    def test_a_foothold_can_still_be_investigated_and_reclaimed_after_a_hidden_retake(self):
        match = compromised_match()
        source = Hex(0, 0)
        node = match.state.nodes[source]
        node.owner, node.disguised_for = 1, 0
        viewer = PlayerViewer(self.screen, match.state.world, match.view_for(0))
        viewer.selected = source
        self.assertEqual(
            viewer.node_action_at(viewer.inspection_button.center), ('cross_check', source)
        )
        match.cross_check(0, source)
        match.advance(500_000_000)
        viewer.view = match.view_for(0)
        self.assertEqual(viewer.handle_click(viewer.capture_button.center), source)
        self.assertIn('Conflicts with report', viewer.selection_notes()[1])
        with patch.object(viewer, 'button') as button:
            viewer.draw_selection()
        self.assertTrue(any('Reclaim' in call.args[1] for call in button.call_args_list))

    def test_only_the_controller_gets_reporting_buttons_and_a_local_claim_preview(self):
        match = compromised_match()
        source = Hex(0, 0)
        attacker = PlayerViewer(self.screen, match.state.world, match.view_for(0))
        attacker.selected = source
        self.assertEqual(
            attacker.node_action_at(attacker.hide_button.center), ('hide_expansion', source)
        )
        match.hide_expansion(0, source)
        attacker.view = match.view_for(0)
        self.assertIn('adjacent owned nodes shown neutral', attacker.selection_notes()[1])
        self.assertEqual(
            attacker.node_action_at(attacker.cover_button.center), ('maintain_cover', source)
        )
        defender = PlayerViewer(self.screen, match.state.world, match.view_for(1))
        defender.selected = source
        self.assertEqual(defender.view.reporting, {})
        self.assertNotEqual(
            defender.node_action_at(defender.hide_button.center), ('hide_expansion', source)
        )

    def test_contradictory_evidence_offers_reclaim_and_another_cross_check(self):
        match = compromised_match()
        target = Hex(0, 0)
        match.cross_check(1, target)
        match.advance(8_000_000_000)
        viewer = PlayerViewer(self.screen, match.state.world, match.view_for(1))
        viewer.selected = target
        self.assertEqual(viewer.handle_click(viewer.capture_button.center), target)
        self.assertEqual(
            viewer.node_action_at(viewer.inspection_button.center), ('cross_check', target)
        )
        self.assertIn('Conflicts with report', viewer.selection_notes()[1])
        with patch.object(viewer, 'button') as button:
            viewer.draw_selection()
        self.assertTrue(any('Reclaim' in call.args[1] for call in button.call_args_list))

    def test_hidden_capital_is_not_drawn_or_listed(self):
        self.assertEqual(self.viewer.player_rows, [])
        with patch.object(self.viewer.art, 'capital_marker') as marker:
            self.viewer.draw(0)
        self.assertEqual(marker.call_count, 1)
        self.assertEqual(marker.call_args.args[-1], 0)

    def test_visible_capital_art_matches_its_reported_player_color(self):
        for player, expected_art in ((0, 'castle-red'), (1, 'castle')):
            with self.subTest(player=player):
                viewer = PlayerViewer(self.screen, self.world, self.match.view_for(player))
                with patch.object(viewer.art, 'sprite', wraps=viewer.art.sprite) as sprite:
                    viewer.draw(0)
                capitals = [
                    call.args[0]
                    for call in sprite.call_args_list
                    if call.args[0].startswith('castle')
                ]
                self.assertEqual(capitals, [expected_art, expected_art])

    def test_shared_player_two_uses_its_private_capital_and_disables_actions_while_waiting(self):
        self.match.advance(2_500_000_000)
        world = read_world(public_world(self.world))
        viewer = PlayerViewer(self.screen, world, self.match.view_for(1), shared=True)
        self.assertFalse(viewer.can_regenerate)
        self.assertEqual(viewer.selected, Hex(4, 0))
        self.assertEqual(viewer.map_label, 'Shared match')
        with patch.object(viewer.art, 'capital_marker') as marker:
            viewer.draw(0)
        self.assertEqual(marker.call_count, 1)
        self.assertEqual(marker.call_args.args[-1], 1)
        viewer.selected = Hex(3, 0)
        viewer.play_enabled = False
        self.assertEqual(viewer.capture_blocker(), 'Match is not running')
        self.assertIsNone(viewer.handle_click(viewer.capture_button.center))

    def test_selecting_an_unknown_enemy_capital_does_not_reveal_its_owner(self):
        self.viewer.selected = Hex(4, 0)
        with patch.object(self.viewer, 'text') as text:
            self.viewer.draw_overlays()
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn('Owner unknown', labels)
        self.assertFalse(any('Player 2' in label for label in labels))

    def test_resource_labels_use_the_latest_player_view(self):
        self.match.advance(5_000_000_000)
        self.viewer.view = self.match.view_for(0)
        with patch.object(self.viewer, 'text') as text:
            self.viewer.draw_summary()
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn('60', labels)
        self.assertIn('+2/s', labels)

    def test_signal_log_groups_repeated_reports_without_claiming_verification(self):
        self.match.advance(7_000_000_000)
        self.viewer.view = self.match.view_for(0)
        self.assertEqual(len(self.viewer.recent_sources()), 1)
        self.assertEqual(len(self.viewer.recent_sources()[0][1]), 3)
        with patch.object(self.viewer, 'text') as text:
            self.viewer.draw_activity()
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn('No ownership changes in latest update', labels)
        self.assertEqual(labels.count('Your capital'), 1)
        self.assertIn('Signals: 0.5s ago', self.viewer.log_label())

    def test_panels_and_controls_fit_small_and_large_windows(self):
        for size in ((800, 600), (960, 640), (1280, 800), (1920, 1080)):
            surface = pygame.Surface(size)
            for viewer in (
                PlayerViewer(surface, self.world, self.match.view_for(0)),
                WorldViewer(surface, self.world),
            ):
                with self.subTest(size=size, viewer=type(viewer).__name__):
                    panels = (
                        viewer.details_rect,
                        viewer.activity_rect,
                        viewer.toolbar,
                        viewer.log_button,
                    )
                    for rect in (*panels, viewer.new_button, viewer.camera.viewport):
                        self.assertTrue(surface.get_rect().contains(rect))
                    for index, rect in enumerate(panels):
                        for other in panels[index + 1 :]:
                            self.assertFalse(rect.colliderect(other))
                    for button in (
                        viewer.home_button,
                        viewer.fit_button,
                        viewer.zoom_in_button,
                        viewer.zoom_out_button,
                    ):
                        self.assertTrue(viewer.toolbar.contains(button))

    def test_overlay_hit_testing_tracks_visibility(self):
        viewer = self.viewer
        self.assertFalse(viewer.map_contains(viewer.details_rect.center))
        viewer.handle_click(viewer.close_button.center)
        self.assertIsNone(viewer.selected)
        self.assertTrue(viewer.map_contains(viewer.details_rect.center))
        self.assertTrue(viewer.map_contains(viewer.activity_rect.center))
        viewer.handle_click(viewer.log_button.center)
        self.assertTrue(viewer.log_open)
        self.assertFalse(viewer.map_contains(viewer.activity_rect.center))
        self.assertFalse(viewer.map_contains(viewer.toolbar.center))
        self.assertIsNone(viewer.tile_at(viewer.activity_rect.center))
        viewer.handle_click(viewer.log_button.center)
        self.assertFalse(viewer.log_open)

    def test_capture_action_uses_reported_neutral_ownership_and_reservations(self):
        viewer = self.viewer
        viewer.selected = Hex(1, 0)
        self.assertIsNone(viewer.handle_click(viewer.capture_button.center))
        self.match.advance(2_500_000_000)
        viewer.view = self.match.view_for(0)
        self.assertFalse(viewer.map_contains(viewer.capture_button.center))
        self.assertEqual(viewer.handle_click(viewer.capture_button.center), Hex(1, 0))
        self.match.start_capture(0, Hex(1, 0))
        viewer.view = self.match.view_for(0)
        self.assertIsNone(viewer.handle_click(viewer.capture_button.center))
        self.match.advance(4_000_000_000)
        viewer.view = self.match.view_for(0)
        with patch.object(viewer, 'text') as text:
            viewer.draw_selection()
        self.assertIn('Awaiting completion report', [call.args[0] for call in text.call_args_list])
        self.match.advance(500_000_000)
        viewer.view = self.match.view_for(0)
        self.assertEqual(viewer.selection_status(), 'Reported as yours')
        self.assertIsNone(viewer.selected_operation())

    def test_disabled_capture_does_not_issue_a_command(self):
        self.match.advance(2_500_000_000)
        self.viewer.selected = Hex(1, 0)
        view = self.match.view_for(0)
        for blocked in (replace(view, compute=0), replace(view, reserved_slots=view.task_capacity)):
            self.viewer.view = blocked
            self.assertIsNotNone(self.viewer.capture_blocker())
            self.assertIsNone(self.viewer.handle_click(self.viewer.capture_button.center))

    def test_fortification_preview_uses_received_defense_without_adding_capture_time(self):
        match = border_match()
        target = Hex(0, 0)
        match.fortify(1, target)
        viewer = PlayerViewer(self.screen, match.state.world, match.view_for(0))
        viewer.selected = target
        with patch.object(viewer, 'text') as text:
            viewer.draw_selection()
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn('4s / 1 task slot', labels)
        self.assertFalse(any('70%' in label for label in labels))
        match.advance(2_000_000_000)
        viewer.view = match.view_for(0)
        match.state.nodes[target].fortified = False
        with patch.object(viewer, 'text') as text:
            viewer.draw_selection()
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn('4s / 1 slot / 70% success', labels)
        self.assertFalse(any(label.startswith('8s /') for label in labels))

    def test_blocked_capture_has_a_failure_label_after_confirmation(self):
        match = border_match(fortification_failure_percent=100)
        target = Hex(0, 0)
        match.fortify(1, target)
        match.start_capture(0, target)
        match.advance(4_500_000_000)
        viewer = PlayerViewer(self.screen, match.state.world, match.view_for(0))
        viewer.selected = target
        with patch.object(viewer, 'text') as text:
            viewer.draw_selection()
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn('Capture failed: fortified', labels)
        self.assertIsNone(viewer.selected_operation())

    def test_fortify_button_issues_the_action_and_previews_its_chance(self):
        with patch.object(self.viewer, 'text') as text:
            self.viewer.draw_selection()
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn('30% block', labels)
        action, target = self.viewer.node_action_at(self.viewer.fortify_button.center)
        self.assertEqual((action, target), ('fortify', self.viewer.view.capital))
        before = self.match.state.players[0].compute
        getattr(self.match, action)(0, target)
        self.assertTrue(self.match.state.nodes[target].fortified)
        self.assertEqual(
            self.match.state.players[0].compute, before - self.match.rules.fortification_cost
        )

    def test_report_markers_only_identify_reported_owned_sources(self):
        self.match.advance(2_500_000_000)
        self.viewer.view = self.match.view_for(0)
        with patch.object(self.viewer, 'draw_source_marker') as marker:
            self.viewer.draw_map_indicators()
        self.assertEqual([call.args[0] for call in marker.call_args_list], [Hex(0, 0)])
        self.match.start_capture(0, Hex(1, 0))
        self.match.advance(4_500_000_000)
        self.viewer.view = self.match.view_for(0)
        with patch.object(self.viewer, 'draw_source_marker') as marker:
            self.viewer.draw_map_indicators()
        self.assertEqual({call.args[0] for call in marker.call_args_list}, {Hex(0, 0), Hex(1, 0)})

    def test_source_age_is_independent_of_neighbor_observation_age(self):
        self.match.advance(2_500_000_000)
        view = self.match.view_for(0)
        self.viewer.view = replace(view, tick=105)
        self.viewer.selected = Hex(0, 0)
        notes = self.viewer.selection_notes()
        self.assertIn('8.0s ago / overdue', notes[0])
        self.assertIn('does not prove', notes[1])
        self.viewer.selected = Hex(1, 0)
        self.assertEqual(
            self.viewer.selection_notes(),
            ['Source: your capital', 'Last received from source: 8.0s ago'],
        )

    def test_overdue_capture_status_check_and_retry_are_visible_without_free_slots(self):
        self.match.advance(2_500_000_000)
        self.match.start_capture(0, Hex(1, 0))
        self.match.network.loss_percent = 100
        self.match.advance(12_000_000_000)
        viewer = self.viewer
        viewer.view = self.match.view_for(0)
        viewer.view = replace(viewer.view, reserved_slots=viewer.view.task_capacity)
        viewer.selected = None
        viewer.handle_click(viewer.tasks_rect.center)
        self.assertEqual(viewer.selected, Hex(1, 0))
        self.assertFalse(viewer.map_contains(viewer.verify_button.center))
        self.assertEqual(viewer.verification_at(viewer.verify_button.center), 1)
        with patch.object(viewer, 'text') as text:
            viewer.draw_selection()
        self.assertIn('Completion overdue', [call.args[0] for call in text.call_args_list])
        viewer.view = replace(viewer.view, compute=0)
        self.assertIsNone(viewer.verification_at(viewer.verify_button.center))
        self.match.verify_operation(0, 1)
        viewer.view = self.match.view_for(0)
        self.assertIsNone(viewer.verification_at(viewer.verify_button.center))
        self.match.advance(8_000_000_000)
        viewer.view = self.match.view_for(0)
        self.assertEqual(viewer.verification_at(viewer.verify_button.center), 1)
        with patch.object(viewer, 'text') as text:
            viewer.draw_selection()
        self.assertIn('Status reply overdue', [call.args[0] for call in text.call_args_list])
        self.match.network.loss_percent = 0
        self.match.verify_operation(0, 1)
        self.match.advance(500_000_000)
        viewer.view = self.match.view_for(0)
        self.assertEqual(viewer.overdue_operations(), ())
        with patch.object(viewer, 'text') as text:
            viewer.draw_selection()
        self.assertIn('Capture confirmed', [call.args[0] for call in text.call_args_list])

    def test_never_received_source_report_is_labeled_overdue_without_claiming_a_crash(self):
        self.match.network.loss_percent = 100
        self.match.advance(8_000_000_000)
        self.viewer.view = self.match.view_for(0)
        self.assertEqual(
            self.viewer.selection_notes(),
            ['No report received / overdue', 'Silence does not prove the node has failed.'],
        )

    def test_adjacent_tiles_do_not_expose_background_at_fractional_zoom(self):
        world = World(1, 1, {Hex(0, 0): Tile(Terrain.GRASS), Hex(1, 0): Tile(Terrain.GRASS)}, ())
        camera = self.viewer.camera
        camera.viewport = pygame.Rect(0, 0, 500, 400)
        camera.center.update(0, 0)
        surface = pygame.Surface((500, 400))
        for zoom in (0.19, 0.37, 0.63, 1.15):
            camera.zoom = zoom
            self.viewer.art.draw(surface, world, camera, None, None, False, 0, {})
            center = camera.to_screen(tile_center(Hex(0, 0)))
            other = camera.to_screen(tile_center(Hex(1, 0)))
            midpoint = (center + other) / 2
            direction = other - center
            tangent = pygame.Vector2(-direction.y, direction.x).normalize()
            for offset in (-0.2, 0, 0.2):
                point = midpoint + tangent * TILE_HEIGHT * zoom * offset
                with self.subTest(zoom=zoom, offset=offset):
                    self.assertNotEqual(
                        tuple(surface.get_at((round(point.x), round(point.y))))[:3], PAPER
                    )


if __name__ == '__main__':
    unittest.main()
