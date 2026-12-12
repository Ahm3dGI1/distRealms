import pygame

from ..game.clock import TICKS_PER_SECOND
from ..game.reports import PlayerView
from .camera import TILE_HEIGHT, TILE_WIDTH, tile_center
from .theme import CARD, DARK, EDGE, GOLD, GREEN, MUTED
from .viewer import WorldViewer


class PlayerViewer(WorldViewer):
    selection_divider = 191

    def __init__(self, screen, world, view: PlayerView, shared=False):
        self.shared = shared
        self.can_regenerate = not shared
        self.play_enabled = True
        self.view = view
        super().__init__(screen, world)
        self.focus_home()

    @property
    def subtitle(self):
        mode = 'Shared test' if self.shared else 'Your realm'
        return f'Player {self.view.player_id + 1} / {mode}'

    @property
    def map_label(self):
        return 'Shared match' if self.shared else super().map_label

    @property
    def observations(self):
        return self.view.observations

    @property
    def vision(self):
        return {
            nearby
            for position, observation in self.observations.items()
            if observation.owner == self.view.player_id
            for nearby in (position, *position.neighbors())
            if nearby in self.world.tiles
        }

    @property
    def capitals(self):
        return {
            position: observation.capital_for
            for position, observation in self.observations.items()
            if observation.capital_for is not None
        }

    def layout(self):
        super().layout()
        self.player_rows = []
        self.details_rect.top -= 38
        self.details_rect.height += 38
        self.close_button.top -= 38
        self.capture_button = pygame.Rect(
            self.details_rect.left + 18, self.details_rect.top + 100, 190, 32
        )
        self.verify_button = pygame.Rect(
            self.details_rect.left + 18, self.details_rect.top + 118, 190, 30
        )
        self.fortify_button = self.capture_button.copy()
        self.conceal_button = self.capture_button.move(0, 40)
        self.inspection_button = self.conceal_button.copy()
        self.cover_button = self.capture_button.copy()
        self.cover_button.width = 92
        self.hide_button = self.cover_button.move(98, 0)
        self.tasks_rect = self.summary_rect.copy()
        self.tasks_rect.width //= 2
        self.tasks_rect.left += self.tasks_rect.width

    def replace_match(self, world, view: PlayerView):
        self.view = view
        super().replace_world(world)
        self.focus_home()

    def focus_home(self):
        self.selected = self.view.capital
        self.camera.focus(tile_center(self.view.capital), 0.75)

    def draw_summary(self):
        x, width = self.summary_rect.left, self.summary_rect.width
        self.metric(x, 'COMPUTE', str(self.view.compute), f'+{self.view.income:g}/s')
        free = max(0, self.view.task_capacity - self.view.reserved_slots)
        overdue = self.overdue_operations()
        if overdue and self.tasks_rect.collidepoint(pygame.mouse.get_pos()):
            pygame.draw.rect(
                self.screen, (50, 66, 57), self.tasks_rect.inflate(-12, -8), border_radius=6
            )
        self.metric(
            x + width // 2,
            'FREE TASK SLOTS',
            f'{free} / {self.view.task_capacity}',
            f'{len(overdue)} overdue' if overdue else '',
        )

    def overdue_operations(self):
        return tuple(
            operation for operation in self.view.operations if operation.overdue(self.view.tick)
        )

    def selected_operation(self):
        return next(
            (
                operation
                for operation in reversed(self.view.operations)
                if operation.target == self.selected and not operation.confirmed
            ),
            None,
        )

    def capture_owner(self):
        observation = self.observations.get(self.selected)
        if observation is None:
            return self.view.player_id
        inspection = self.view.inspections.get(self.selected)
        if observation.owner == self.view.player_id and inspection is not None:
            return inspection.owner
        return observation.owner

    def capture_blocker(self):
        if not self.play_enabled or self.view.winner is not None:
            return 'Match is not running'
        if not any(
            (observation := self.observations.get(neighbor)) is not None
            and observation.owner == self.view.player_id
            for neighbor in self.selected.neighbors()
        ):
            return 'Needs an adjacent owned node'
        if self.view.task_capacity - self.view.reserved_slots < self.view.capture_slots:
            return 'Wait for a free task slot'
        if self.view.compute < self.view.capture_cost:
            return f'Need {self.view.capture_cost} compute'
        return None

    def handle_click(self, point):
        if self.tasks_rect.collidepoint(point) and self.overdue_operations():
            self.selected = self.overdue_operations()[0].target
            self.camera.focus(tile_center(self.selected), max(0.75, self.camera.zoom))
            return None
        if self.selected is not None and self.capture_button.collidepoint(point):
            observation = self.observations.get(self.selected)
            if (
                observation is not None
                and self.capture_owner() != self.view.player_id
                and not self.selected_operation()
            ):
                if self.capture_blocker() is None:
                    return self.selected
            return None
        return super().handle_click(point)

    def node_action_at(self, point):
        observation = self.observations.get(self.selected)
        control = self.view.reporting.get(self.selected)
        if (
            self.play_enabled
            and self.view.winner is None
            and observation is not None
            and self.selected_operation() is None
            and self.inspection_button.collidepoint(point)
            and observation.owner == self.view.player_id
            and self.view.compute >= self.view.inspection_cost
            and not self.inspection_cooling_down()
        ):
            return 'cross_check', self.selected
        if control is not None and self.capture_owner() == self.view.player_id:
            if self.play_enabled and self.view.winner is None:
                if self.cover_button.collidepoint(point) and control.mode != 'cover':
                    return 'maintain_cover', self.selected
                if self.hide_button.collidepoint(point) and control.mode != 'hide_expansion':
                    return 'hide_expansion', self.selected
            return None
        if (
            self.play_enabled
            and self.view.winner is None
            and observation is not None
            and observation.owner is not None
            and observation.owner != self.view.player_id
            and observation.capital_for is None
            and self.selected_operation() is None
            and self.capture_blocker() is None
            and self.conceal_button.collidepoint(point)
        ):
            return 'conceal', self.selected
        if (
            self.play_enabled
            and self.view.winner is None
            and observation is not None
            and self.capture_owner() == self.view.player_id
            and not observation.fortified
            and self.selected_operation() is None
            and self.view.compute >= self.view.fortification_cost
            and self.fortify_button.collidepoint(point)
        ):
            return 'fortify', self.selected
        return None

    def inspection_cooling_down(self):
        started = self.view.inspection_started.get(self.selected)
        deadline = self.view.inspection_deadlines.get(self.selected)
        if deadline is None and started is not None:
            deadline = started + self.view.inspection_timeout_ticks
        return deadline is not None and self.view.tick < deadline

    def verification_at(self, point):
        operation = self.selected_operation()
        if (
            self.play_enabled
            and self.view.winner is None
            and operation is not None
            and operation.overdue(self.view.tick)
            and not operation.verification_pending(self.view.tick)
            and self.view.compute >= self.view.verification_cost
            and self.verify_button.collidepoint(point)
        ):
            return operation.id
        return None

    def draw_selection(self):
        super().draw_selection()
        x, y = self.details_rect.left + 18, self.details_rect.top
        control = self.view.reporting.get(self.selected)
        if control is not None and self.capture_owner() == self.view.player_id:
            enabled = self.play_enabled and self.view.winner is None
            self.button(
                self.cover_button,
                'Maintain cover',
                primary=control.mode == 'cover',
                enabled=enabled,
            )
            self.button(
                self.hide_button,
                'Hide expansion',
                primary=control.mode == 'hide_expansion',
                enabled=enabled,
            )
            self.draw_cross_check_button()
            self.text('Reporting policy / no compute cost', x, y + 175, MUTED, self.small)
            return
        operation = self.selected_operation()
        if operation is not None:
            remaining = max(0, operation.finishes_tick - self.view.tick)
            if operation.verification_pending(self.view.tick):
                self.text('Checking task status...', x, y + 100, GREEN, self.small)
                self.text('Reply pending / slot still held.', x, y + 124, MUTED, self.small)
            elif operation.overdue(self.view.tick):
                retried = operation.verification_deadline_tick is not None
                self.text(
                    'Status reply overdue' if retried else 'Completion overdue',
                    x,
                    y + 96,
                    GOLD,
                    self.small,
                )
                cost = self.view.verification_cost
                enabled = self.play_enabled and self.view.compute >= cost
                label = (
                    f'Check status / {cost} compute' if enabled else f'Need {cost} compute to check'
                )
                self.button(self.verify_button, label, primary=True, enabled=enabled)
            elif remaining:
                self.text(
                    f'Capturing / {remaining / TICKS_PER_SECOND:.1f}s left',
                    x,
                    y + 104,
                    GREEN,
                    self.small,
                )
                fraction = (self.view.tick - operation.started_tick) / (
                    operation.finishes_tick - operation.started_tick
                )
                pygame.draw.rect(self.screen, EDGE, (x, y + 131, 190, 5), border_radius=2)
                pygame.draw.rect(
                    self.screen, GREEN, (x, y + 131, round(190 * fraction), 5), border_radius=2
                )
            else:
                self.text('Awaiting completion report', x, y + 100, GREEN, self.small)
                self.text('Task slot remains reserved.', x, y + 124, MUTED, self.small)
            return
        previous = next(
            (
                operation
                for operation in reversed(self.view.operations)
                if operation.target == self.selected and operation.confirmed
            ),
            None,
        )
        if previous is not None:
            outcome = {
                'captured': 'Capture confirmed',
                'unavailable': 'Capture failed: target claimed',
                'source_lost': 'Capture stopped: source lost',
                'defended': 'Capture failed: fortified',
            }[previous.outcome]
            if previous.disguised and previous.outcome == 'captured':
                outcome = 'Concealed capture confirmed'
            self.text(
                outcome, x, y + 175, GREEN if previous.outcome == 'captured' else GOLD, self.small
            )
        observation = self.observations.get(self.selected)
        if observation is not None and self.capture_owner() == self.view.player_id:
            if observation.fortified:
                self.text(
                    f'Fortified / {self.view.fortification_failure_percent}% block chance',
                    x,
                    y + 110,
                    GREEN,
                    self.small,
                )
            else:
                cost = self.view.fortification_cost
                self.button(
                    self.fortify_button,
                    f'Fortify / {cost} compute',
                    enabled=self.play_enabled
                    and self.view.winner is None
                    and self.view.compute >= cost,
                )
                self.text(
                    f'{self.view.fortification_failure_percent}% block',
                    self.details_rect.right - 80,
                    y + 149,
                    MUTED,
                    self.small,
                )
        if observation is not None and self.capture_owner() != self.view.player_id:
            blocker = self.capture_blocker()
            name = 'Reclaim' if observation.owner == self.view.player_id else 'Capture'
            self.button(
                self.capture_button,
                blocker or f'{name} / {self.view.capture_cost} compute',
                primary=True,
                enabled=blocker is None,
            )
            duration = self.view.capture_ticks / TICKS_PER_SECOND
            if previous is None:
                detail = f'{duration:g}s / {self.view.capture_slots} task slot'
                if observation.fortified:
                    detail = f'{duration:g}s / {self.view.capture_slots} slot / {100 - self.view.fortification_failure_percent}% success'
                self.text(detail, x, y + 175, MUTED, self.small)
            if (
                observation.owner is not None
                and observation.owner != self.view.player_id
                and observation.capital_for is None
            ):
                self.button(self.conceal_button, 'Capture concealed', enabled=blocker is None)
        if observation is not None and observation.owner == self.view.player_id:
            self.draw_cross_check_button()

    def draw_cross_check_button(self):
        cooling = self.inspection_cooling_down()
        label = (
            'Cross-check requested'
            if cooling
            else f'Cross-check / {self.view.inspection_cost} compute'
        )
        self.button(
            self.inspection_button,
            label,
            enabled=self.play_enabled
            and self.view.winner is None
            and not cooling
            and self.view.compute >= self.view.inspection_cost,
        )

    def selection_status(self):
        observation = self.observations.get(self.selected)
        if not self.world.tiles[self.selected].terrain.passable:
            return 'Impassable terrain'
        if observation is None:
            return 'Owner unknown'
        if observation.owner is None:
            return 'Reported neutral'
        if observation.owner == self.view.player_id:
            return 'Your capital' if self.selected in self.capitals else 'Reported as yours'
        return f'Reported: Player {observation.owner + 1}'

    def selection_notes(self):
        if not self.world.tiles[self.selected].terrain.passable:
            return ['No node on this terrain.', 'Water and highlands cannot be claimed.']
        observation = self.observations.get(self.selected)
        if observation is None:
            return ['No ownership report received.', 'Nearby owned nodes reveal this area.']
        control = self.view.reporting.get(self.selected)
        if control is not None and self.capture_owner() == self.view.player_id:
            hidden = sum(
                claim is None
                and (known := self.observations.get(position)) is not None
                and known.owner == self.view.player_id
                for position, claim in control.claims
            )
            behavior = (
                f'{hidden} adjacent owned nodes shown neutral'
                if control.mode == 'hide_expansion'
                else 'Neighbor claims follow normal reports'
            )
            return [
                f'Reports this node as Player {control.former_owner + 1}',
                behavior,
                'Other sources can contradict this claim.',
            ]
        inspection = self.view.inspections.get(self.selected)
        started = self.view.inspection_started.get(self.selected)
        if started is not None and (inspection is None or inspection.observed_tick < started):
            if self.inspection_cooling_down():
                return ['Cross-check reply pending.', 'Another observer is checking this node.']
            return ['Cross-check reply overdue.', 'Retry the check; silence proves no failure.']
        if inspection is not None:
            age = (self.view.tick - inspection.observed_tick) / TICKS_PER_SECOND
            owner = 'neutral' if inspection.owner is None else f'Player {inspection.owner + 1}'
            status = (
                'Conflicts with report'
                if inspection.owner != observation.owner
                else 'Matches report'
            )
            return [
                f'Cross-check: {owner} / {age:g}s ago',
                f'{status} / via {inspection.observer.q}, {inspection.observer.r}',
            ]
        source = self.selected if observation.owner == self.view.player_id else observation.observer
        received = self.view.last_received.get(source)
        if received is None:
            if self.view.source_overdue(source):
                return [
                    'No report received / overdue',
                    'Silence does not prove the node has failed.',
                ]
            return ['No report from this node yet.', 'Nearby owned nodes report this area.']
        elapsed = self.view.tick - received
        age = f'{elapsed / TICKS_PER_SECOND:.1f}s ago'
        if observation.owner == self.view.player_id:
            if self.view.source_overdue(source):
                return [
                    f'Last report: {age} / overdue',
                    'Silence does not prove the node has failed.',
                ]
            return [f'Last report from this node: {age}', 'Updates this node and its neighbors.']
        name = 'your capital' if source == self.view.capital else f'node {source.q}, {source.r}'
        return [f'Source: {name}', f'Last received from source: {age}']

    def draw_map_indicators(self):
        self.screen.set_clip(self.camera.viewport)
        for position, observation in self.observations.items():
            if observation.owner != self.view.player_id:
                continue
            point = self.camera.to_screen(tile_center(position))
            if self.camera.viewport.collidepoint(point):
                self.draw_source_marker(position, point)
        for operation in self.overdue_operations():
            point = self.camera.to_screen(tile_center(operation.target))
            center = (
                round(point.x + TILE_WIDTH * self.camera.zoom * 0.26),
                round(point.y - TILE_HEIGHT * self.camera.zoom * 0.22),
            )
            radius = 8 if self.camera.zoom >= 0.6 else 3
            pygame.draw.circle(self.screen, DARK, center, radius + 2)
            pygame.draw.circle(self.screen, GOLD, center, radius)
            if self.camera.zoom >= 0.6:
                label = self.small.render('!', True, DARK)
                self.screen.blit(label, label.get_rect(center=center))
        control = self.view.reporting.get(self.selected)
        if (
            control is not None
            and control.mode == 'hide_expansion'
            and self.capture_owner() == self.view.player_id
        ):
            for position, claim in control.claims:
                known = self.observations.get(position)
                if claim is None and known is not None and known.owner == self.view.player_id:
                    point = self.camera.to_screen(tile_center(position))
                    pygame.draw.circle(
                        self.screen,
                        GOLD,
                        (round(point.x), round(point.y)),
                        max(3, round(7 * self.camera.zoom)),
                        1,
                    )
        self.screen.set_clip(None)

    def draw_source_marker(self, position, point):
        received = self.view.last_received.get(position)
        elapsed = None if received is None else self.view.tick - received
        color = GOLD if self.view.source_overdue(position) else MUTED if elapsed is None else GREEN
        bottom = point.y + TILE_HEIGHT * self.camera.zoom / 2
        if self.camera.zoom < 0.6:
            radius = max(1, round(4 * self.camera.zoom))
            center = round(point.x), round(bottom - radius - 2)
            pygame.draw.circle(self.screen, CARD, center, radius + 1)
            pygame.draw.circle(self.screen, color, center, radius)
            return
        age = '...' if elapsed is None else f'{elapsed // TICKS_PER_SECOND}s'
        label = self.small.render(age, True, CARD)
        rect = pygame.Rect(0, 0, label.get_width() + 24, 22)
        rect.midtop = round(point.x), round(bottom - 26)
        pygame.draw.rect(self.screen, DARK, rect, border_radius=6)
        pygame.draw.circle(self.screen, color, (rect.left + 8, rect.centery), 3)
        self.screen.blit(label, (rect.left + 16, rect.top + 2))

    def log_label(self):
        if self.log_open:
            return 'Hide signal log [L]'
        if not self.view.reports:
            return 'Signals: listening [L]'
        age = (self.view.tick - self.view.reports[-1].received_tick) / TICKS_PER_SECOND
        return f'Signals: {age:.1f}s ago [L]'

    def recent_sources(self):
        sources = {}
        for received in reversed(self.view.reports):
            sources.setdefault(received.report.route[0], []).append(received)
        return list(sources.items())

    @property
    def activity_height(self):
        return 154 if not self.view.reports else 86 + 88 * len(self.recent_sources())

    def draw_activity(self):
        rect = self.activity_rect
        x = rect.left + 18
        self.text('Signal log', x, rect.top + 14, font=self.heading)
        self.text(
            f'{len(self.observations)} nodes with ownership reports',
            x,
            rect.top + 42,
            MUTED,
            self.small,
        )
        security = (
            f'{self.view.rejected_reports} invalid signatures rejected'
            if self.view.rejected_reports
            else 'Origin checked / claims may still be false'
        )
        self.text(security, x, rect.top + 59, MUTED, self.small)
        if not self.view.reports:
            self.text('Listening for the first report...', x, rect.top + 86, MUTED)
            interval = self.view.report_interval_ticks / TICKS_PER_SECOND
            hop = self.view.report_hop_ticks / TICKS_PER_SECOND
            self.text(
                f'Every {interval:g}s / {hop:g}s per connection.',
                x,
                rect.top + 112,
                MUTED,
                self.small,
            )
            return
        count = (rect.height - 76) // 88
        for index, (origin, updates) in enumerate(self.recent_sources()[:count]):
            received = updates[0]
            source = (
                'Your capital' if origin == self.view.capital else f'Node {origin.q}, {origin.r}'
            )
            age = (self.view.tick - received.received_tick) / TICKS_PER_SECOND
            y = rect.top + 76 + index * 88
            pygame.draw.circle(self.screen, GREEN, (x + 3, y + 8), 3)
            self.text(source, x + 16, y - 2)
            self.text(f'{age:.1f}s ago', rect.right - 76, y, MUTED, self.small)
            transit = (
                max(1, len(received.report.route) - 1)
                * self.view.report_hop_ticks
                / TICKS_PER_SECOND
            )
            self.text(
                f'{len(received.report.observations)} observations / {transit:g}s transit',
                x + 16,
                y + 21,
                MUTED,
                self.small,
            )
            if len(updates) > 1:
                previous = dict(updates[1].report.observations)
                changed = sum(
                    position not in previous
                    or (observation.owner, observation.capital_for)
                    != (previous[position].owner, previous[position].capital_for)
                    for position, observation in received.report.observations
                )
                detail = (
                    f'{changed} ownership changes'
                    if changed
                    else 'No ownership changes in latest update'
                )
            else:
                detail = 'First update in recent history'
            self.text(detail, x + 16, y + 42, GREEN, self.small)
            pygame.draw.line(self.screen, EDGE, (x, y + 71), (rect.right - 18, y + 71))
