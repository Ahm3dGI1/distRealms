# DistRealms

A real-time strategy game inspired by distributed systems.

The window shows Player 1's map, incoming reports, and live compute production.
Ownership becomes known through delayed observations. You can capture neutral
nodes, expand your reporting network, and increase compute income. Enemy takeovers,
AI, and internet multiplayer are still planned. A local two-window shared-match
test mode is available; there is no turn-based or hotseat mode.

## Run

Requires Python 3.11 or newer. From the project folder in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Use a particular seed or map size:

```powershell
.\.venv\Scripts\python.exe main.py --seed 42 --radius 9 --players 2
```

The original full-map generator view is available for development:

```powershell
.\.venv\Scripts\python.exe main.py --seed 42 --preview
```

On macOS/Linux, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

## Two-window shared testing

Start one match with two independent player windows:

```powershell
.\.venv\Scripts\python.exe main.py --test-match --seed 42
```

For reliable capture testing, add `--message-loss 0`; increase it to exercise
missing reports and recovery. Map size, seed, and simulated loss are chosen by
the launcher. It starts one local host on an available port and opens Player 1
and Player 2 in separate processes. Each window controls its own capital, compute,
captures, and status checks. The match clock waits for both players to connect.

Closing either window ends play in the other, which keeps its last view available
for inspection. Close both windows and run the command again to restart. The
launcher cleans up its host and player processes when it exits. Regeneration with
**R** is disabled in shared windows so one player cannot restart the other's game.

You can also run the host separately, then run the join command in two terminals:

```powershell
.\.venv\Scripts\python.exe main.py --host --seed 42 --message-loss 0
.\.venv\Scripts\python.exe main.py --join
```

Host/join defaults to port 49720; use the same `--port` value for all three
processes to choose another. The host's map and loss settings apply to both
players. Connections currently stay on this computer through `127.0.0.1`.
Internet hosting, reconnection, and a menu are not implemented yet. Shared testing
currently supports two players and neutral expansion; enemy takeovers and victory
remain future work.

The host runs the only simulation. Clients send capture/status-check commands
and receive private player snapshots about ten times a second. Public terrain
is sent once, without the generation seed or unreported capital locations.
Commands are bound to the connected player and repeated command IDs cannot charge
twice. Clients never advance their own copy of the match. The real connection is
separate from the host's simulated report delay/loss, so a command being accepted
does not mean its in-game completion has reached the capital.

## Map controls

- Drag with the mouse to pan; scroll to zoom around the pointer.
- Click a tile to open its field card; use the card's close button to clear it.
- **L** opens the signal log. In `--preview`, it opens the capital roster instead; click a player to locate them.
- The bottom-right map controls offer zoom, Fit, and Home.
- **R** generates a new seed; **F** fits the map; **G** toggles the grid.
- **H** centers on your capital (the first capital in `--preview`).
- **Esc** closes the window.

The player view starts with only your capital's ownership known. Nodes report
every two seconds, with a half-second minimum delivery delay. The first frontier
report can arrive after 2.5 seconds; message loss can postpone it. Click a tile to see its reported owner and the
source of that information. Unconfirmed areas use muted terrain colors; terrain itself is
public. A strong gold outline marks the selected province, while a thin light
outline follows the pointer. The floating field card leads with reported ownership, followed by terrain,
the reporting node and the time since its last report arrived. Reports describe the last known state,
not a guarantee of current ownership. The top bar keeps compute, income, and free
versus total task slots visible. Click an overdue task count to locate its node. The signal log groups recent deliveries by source and
compares the latest two reports from that source for ownership changes. With the
log closed, its button shows the age of the latest delivery.

The initial window fits the desktop. Panels adapt when resizing down to 800×600,
and a fitted map refits automatically after a resize. Panning or focusing Home
preserves your chosen map position instead.

Small markers on reported owned nodes show when the capital last received a
report from that source. The number is receipt age, not a separate timer on each
neighboring tile. Markers shrink to dots when zoomed out. Amber means no report
has arrived from that source for eight seconds; it does not prove a crash or a
capture. A node with no received report yet shows an ellipsis, which also turns
amber once its first report is overdue. Receipt tracking
survives eviction from the short signal log.

## Neutral capture

Wait for a neutral node to be reported, select one adjacent to your territory,
and click **Capture** in its field card. A capture costs 20 compute, takes four
seconds, and reserves one task slot. These are provisional balancing values in
`MatchRules`. If compute or slots are unavailable, wait before starting more work;
there is no queue yet. Only neutral nodes can be captured in this checkpoint.

A captured standard node adds 1 compute/second and one total task slot. Income
begins on the next simulation tick. The capture's original slot stays reserved
until its completion report reaches the capital. The card shows progress and then
an awaiting-report state. A normal ownership observation does not substitute for
that completion. More distant captures have longer return routes; they also
extend your automatically reported frontier.

The launching node must remain controlled throughout the operation. If it is
lost, the work stops. A target claimed by someone else before completion stays
with that player. Started work does not refund its cost. Captures finishing on
the same tick resolve in operation-ID order. These cases are covered in simulation
checks; enemy attacks cannot be issued through the current interface.

## Message loss and recovery

By default, each generated report has a seeded 10% chance of being dropped.
Map reports, original task completions, and status-check replies all use this
transport. Loss is simulated for a whole report, not independently at each hop.
The same seed and timed commands reproduce the same loss sequence.

A lost map report leaves the old map and source receipt time intact. Later
periodic reports can refresh map knowledge, but they do not resend missing task
completions. Eight seconds after a capture's planned finish, a missing completion
becomes **overdue** and its slot remains reserved. This is a timeout-based failure
detector: it flags missing evidence without claiming to know what failed. An amber
exclamation marks the target, and the top resource bar shows an overdue count.

Select that target and click **Check status**. This costs 5 compute and requires
no free task slots. It asks the launching node for the existing operation result;
it does not run another capture. A reply takes the usual route delay and can be
lost or fail to arrive if the source is no longer reachable. After eight seconds
without a reply, the card allows another paid check. There is no automatic retry,
and a timeout never releases the slot. A delivered completion releases it once,
even if an original result and a status-check reply both arrive.

To adjust loss for testing:

```powershell
.\.venv\Scripts\python.exe main.py --seed 42 --message-loss 0
.\.venv\Scripts\python.exe main.py --seed 42 --message-loss 40
```

Zero disables simulated drops; 40 makes missing messages easier to encounter.
This option accepts integers from 0 to 100. A value of 100 drops every new report,
including the first frontier update. Status requests are scheduled directly;
outward command transmission is not simulated.

The default hexagonal world has 271 tiles. Terrain forms regions rather than being
randomized independently for each tile. Worlds currently use only the green grass
(temperate) biome, with lush plains, grassy hills, forests, rocky highlands, and
water. Desert, alpine, and wetland regions are deferred. Grass and forest remain
traversable; water and highlands are not. Decorative hills have no extra yield or
movement rules. Small disconnected land areas are removed.

The artwork uses flat-topped hexes, and map placement, camera fitting, selection,
and click detection use that same geometry. The same seed remains reproducible
with this version.

Dirt paths appear between adjacent nodes with the same reported owner, including
redundant links. They visualize the adjacency graph that reports can travel through;
players do not need to construct roads. Unknown, neutral, and opposing neighbors
are not joined. Paths follow received ownership claims rather than hidden engine
state, so a visible road does not guarantee current control or successful delivery.

Capitals are randomly placed on connected land with at least four open neighbors,
at least ten other tiles reachable within two steps, and a walking distance of at
least the map radius between starts. Nearby expansion space differs by at most
three tiles. These checks reduce bad starts; economic and combat balance still
need playtesting.

Radius can be 5–20 and generation can place 2–4 capitals. The `--players` option
sets starting capitals in local mode, not AI opponents. Shared testing requires
exactly two players, each controlled through their own window. Only `--preview` shows every
capital; the normal player view draws capitals that have actually been reported.

## Project layout

```text
assets/world-map/           Painted terrain, capitals, paths, attribution
assets/kenney/hexagon-pack/  Previous artwork, retained with its CC0 license
src/distrealms/world/       Hex coordinates, terrain model, generator
src/distrealms/game/        Match state, clock, economy, knowledge, report routing
src/distrealms/view/        Camera, sprite rendering, map interface
src/distrealms/multiplayer/ Local host, client, JSON snapshots, two-window launcher
src/distrealms/cli.py       Launch options and argument validation
src/distrealms/app.py       Local/shared mode setup, input, and drawing loop
tests/                     Simulation, reporting, and interface checks
main.py                    Entry point
```

The feature roadmap is kept locally in `docs/roadmap.md` and excluded from Git
for now.

## Match foundation

The match model runs without Pygame. Each player starts with their capital and 50
compute. Capitals generate 2 compute/second and standard nodes generate 1; these
values are configurable in `MatchRules`.

```python
from src.distrealms.game.match import Match
from src.distrealms.world.generation import generate_world

match = Match(generate_world(42))
match.advance(3_000_000_000)
print(match.state.players[0].compute)
```

This advances three seconds and prints `56`. `advance` takes elapsed nanoseconds,
accumulates partial frames, and runs ten simulation ticks per second. Fractional
income is carried forward rather than rounded away each tick.

`spend_compute(player_id, amount)` returns `False` without changing the balance
when funds are insufficient. Invalid costs and unknown players raise `ValueError`.
Future operations will use this boundary rather than deducting compute in the UI.

`task_capacity(player_id)` returns total capacity: two slots per capital and one
per standard node. `reserved_slots(player_id)` counts running and unconfirmed
captures. `start_capture(player_id, target)` validates reported neutral ownership,
adjacency, capacity and compute before charging; rejected commands change nothing.
It returns an operation ID. Each player's view includes only their own operation
snapshots, with outcomes withheld until the completion report arrives. Duplicate
completion reports cannot release slots twice or repeat a capture.
`verify_operation(player_id, operation_id)` spends compute on an overdue task's
status request without reserving a slot. Unknown tasks, early checks, insufficient
compute, and checks already in progress are rejected without a charge.
The player interface reads a snapshot from `match.view_for(0)`, which includes only
that player's resources, received observations, and recent report history.

## Reporting rules

Owned nodes observe themselves and adjacent traversable nodes. Reports follow a
shortest path through connected owned nodes toward the capital, with deterministic
route selection. Each report takes half a second per edge, with a half-second
minimum even for reports originating at the capital. Intervals and delays can be
changed in `MatchRules`; time is measured in ten simulation ticks per second.

Reports snapshot ownership when created, so a delayed report can already be stale
on arrival. Older observations never overwrite newer ones, and duplicate report
IDs are ignored. Recent history retains the last eight received reports, while
per-source receipt timestamps and accepted operation results persist separately.

At delivery, the route must still belong to the reporting player. If it no longer
does, that report is discarded and old knowledge is retained. Newly generated
reports can use another connected route. Transport currently abstracts the route
into one scheduled delivery rather than moving each message edge by edge.

Periodic reports act as heartbeats. Per-source receipt tracking is separate from
neighbor observations: a report about a node cannot reset that node's own receipt
timer. Each owned source starts an expectation timer when it becomes known, so a
first report that never arrives can still become overdue.

Signatures, hostile reports, disguised ownership, and variable transport jitter
are not implemented yet. Ordinary reports currently contain truthful observations;
authentication and deception belong to later milestones.

## Checks

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py --seed 42 --screenshot world.png
```

The screenshot option renders once without opening a window, then exits. Its output
is for visual inspection and is not needed to run the game.

Current artwork is **World Map Hex Tiles** by Ross McConnell / 2-Minute Tabletop,
used under **CC BY-NC 4.0** for this non-commercial prototype. Commercial use
requires separate permission. See [the original pack](https://2minutetabletop.com/product/world-map-hex-tiles/)
and [asset attribution and adaptation notes](assets/world-map/SOURCE.md).
Original imported PNGs are unchanged; scaling, mild desaturation, and road
brightening/mirroring happen at runtime.

The previous Kenney Hexagon Pack files remain under their original CC0 license;
they are no longer used by the current renderer. Their provenance is retained in
[assets/kenney/hexagon-pack/SOURCE.md](assets/kenney/hexagon-pack/SOURCE.md).
