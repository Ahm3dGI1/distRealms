# DistRealms roadmap

## Direction

A real-time strategy game on a generated hex map. Players build kingdoms, expand
their territory, and decide how much compute to spend keeping their information
reliable. Distributed-systems concepts inspire the rules; the game itself is a
normal, centralized simulation.

- Local mode means single-player against AI. There is no hotseat mode.
- Online multiplayer uses the same rules, with a host validating player commands.
- Each player starts with one randomly assigned capital on a viable tile.
- Capture the opposing capital is the starting win condition.
- Compute is the only planned resource for the first playable match.

Start with two players. World generation can place up to four capitals so we can
inspect layouts, but that does not mean four-player matches are implemented.

## 1. World generation — current work

- [x] A reproducible seed and a hexagonal world boundary.
- [x] Terrain regions: grass, forest, highlands, and water.
- [x] One connected area of traversable land.
- [x] Random capitals with minimum spacing and comparable nearby expansion space.
- [x] A map viewer with pan, zoom, selection, and regeneration.
- [x] Reusable terrain art, with its source and license kept in the repository.
- [ ] Playtest chokepoints and the availability of alternative routes.

Default target: a radius-nine world, or 271 hexes. This is a starting point for
playtesting, not a final map size. Water and highlands are impassable initially;
grass and forests are traversable. Forest costs and terrain bonuses are undecided.

Done when seeds reproduce the same terrain and capitals, starts can reach each
other over land, and the map remains readable at different zoom levels. The viewer
shows the entire map to help inspect generation; it is not the eventual player view.

## 2. Real-time match foundation

- [ ] A simulation clock independent of drawing speed.
- [ ] Local single-player match setup and a minimal AI opponent.
- [ ] Capital ownership, territory, compute income, and action costs.
- [ ] Select a province and issue an expansion order to an adjacent province.
- [ ] Orders take time; show their progress and let players cancel where sensible.
- [ ] Capture a capital, finish the match, and offer a restart.

Playtest question: does the opening offer useful choices, or is expansion just
clicking the cheapest neighboring tile? Try 15–25 minute matches as an initial goal.

## 3. Scouting and uncertain information

- [ ] Separate the actual world state from each player's last received reports.
- [ ] Scouts and messenger travel time.
- [ ] Fog of war, last contact time, and clearly marked stale ownership.
- [ ] Heartbeat requests, delayed replies, and occasional lost messages.
- [ ] Retrying and alternate observations; silence must not mean confirmed failure.

Playtest question: can a player make an informed gamble and understand the outcome?
Loss should create a decision, not force repeated clicking or unexplained waiting.

## 4. Combat and defensive choices

- [ ] Attack warnings, travel time, defensive strength, and clear results.
- [ ] Reinforcement versus expansion as competing uses of compute.
- [ ] Terrain and frontier positions that affect attacks.
- [ ] Recovery options so one early mistake does not settle every match.

Decide combat numbers through small scenarios before adding unit types or upgrades.

## 5. Roads and communication

- [ ] Roads connecting provinces and visible messenger routes.
- [ ] Blocked roads and isolated territory.
- [ ] Alternative routes and their construction or maintenance costs.
- [ ] Optional automatic monitoring to reduce repetitive tasks.

DS inspiration: connectivity, latency, network partitions, and failure detection.
Decide how isolated territory contributes compute before implementing road sabotage.

## 6. Online multiplayer

- [ ] Host/join flow, lobby, player readiness, and shared map setup.
- [ ] Send commands to the host; distribute only each player's permitted view.
- [ ] Handle invalid commands, disconnects, and match termination.
- [ ] LAN testing, followed by a practical internet hosting option.
- [ ] Keep actual network delay separate from simulated messenger delay.

Keep input, simulation, and rendering separate from the beginning. Start with direct
host/join; accounts, matchmaking, and persistent servers are outside the initial scope.

## 7. Information warfare

- [ ] Neighbor confirmations and redundant observations.
- [ ] Compromise as a separate action from capture.
- [ ] Compromised provinces can selectively drop or falsify reports.
- [ ] Counterplay through investigations and independent routes.
- [ ] Royal seals and sequence numbers as rules for authenticating reports.
- [ ] Council/quorum decisions only if they add an interesting strategic choice.

These are game mechanics, not implementations of production consensus or cryptography.
Introduce one source of uncertainty at a time so players can learn to reason about it.

## 8. Presentation and balance

- [ ] Consistent terrain, buildings, banners, roads, and interface art.
- [ ] Messenger animation, useful sound cues, and readable feedback.
- [ ] Color-independent player identification and adjustable interface scale.
- [ ] A short tutorial scenario built around a meaningful decision.
- [ ] Save/load and settings once the match model settles.
- [ ] Record playtest findings and tune maps, costs, timings, and AI.

## Questions to settle through playtesting

- How long should opponents expand before their interests collide?
- Which locations are valuable enough to fight over?
- How much monitoring can be automated without removing the interesting choices?
- How can a player recover when their information is wrong?
- Does reliability spending compete meaningfully with expansion and defense?
- Do different seeds create different strategies without unfair opening positions?

## Asset direction

Use Kenney's [Hexagon Pack](https://kenney.nl/assets/hexagon-pack) as the first 2D
art source. It is CC0, so we can reuse and modify it. Keep the included license and
a record of selected files. Aim for a coherent illustrated board-game look:
terrain stays visible, ownership uses banners/borders, and capitals use castles.
Avoid mixing unrelated packs until the map's visual style is settled.
