# DistRealms

A real-time strategy game inspired by distributed systems.

The window shows Player 1's map, incoming reports, and live compute production.
Ownership becomes known through delayed observations. Capture, AI, and online
multiplayer are planned; there is no turn-based or hotseat mode.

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

## Map controls

- Drag with the mouse to pan; scroll to zoom around the pointer.
- Click a tile to open its field card; use the card's close button to clear it.
- **L** opens the signal log. In `--preview`, it opens the capital roster instead; click a player to locate them.
- The bottom-right map controls offer zoom, Fit, and Home.
- **R** generates a new seed; **F** fits the map; **G** toggles the grid.
- **H** centers on your capital (the first capital in `--preview`).
- **Esc** closes the window.

The player view starts with only your capital's ownership known. Nodes report
every two seconds, with a half-second minimum delivery delay. Wait about 2.5 seconds
for the first frontier report. Click a tile to see its reported owner, observer,
and observation age. Unconfirmed areas use muted terrain colors; terrain itself is
public. A strong gold outline marks the selected province, while a thin light
outline follows the pointer. The floating field card leads with reported ownership, followed by terrain,
observation age, and the reporting node. Reports describe the last known state,
not a guarantee of current ownership. The top bar keeps compute, income, and total
task capacity visible. The signal log groups recent deliveries by source and
compares the latest two reports from that source for ownership changes. With the
log closed, its button shows the age of the latest delivery.

The initial window fits the desktop. Panels adapt when resizing down to 800×600,
and a fitted map refits automatically after a resize. Panning or focusing Home
preserves your chosen map position instead.

The current prototype has no expansion controls, so reports cover the capital and
its adjacent nodes. The backend supports multi-hop reporting as territory grows.

The default hexagonal world has 271 tiles. Terrain forms regions rather than being
randomized independently for each tile. Grass and forest are traversable; water
and highlands are not. Small disconnected land areas are removed.

Capitals are randomly placed on connected land with at least four open neighbors,
at least ten other tiles reachable within two steps, and a walking distance of at
least the map radius between starts. Nearby expansion space differs by at most
three tiles. These checks reduce bad starts; economic and combat balance still
need playtesting.

Radius can be 5–20 and generation can place 2–4 capitals. The `--players` option
sets starting capitals, not active opponents yet. Only `--preview` shows every
capital; the normal player view draws capitals that have actually been reported.

## Project layout

```text
assets/kenney/hexagon-pack/  Terrain and castle sprites, license, source
src/distrealms/world/       Hex coordinates, terrain model, generator
src/distrealms/game/        Match state, clock, economy, knowledge, report routing
src/distrealms/view/        Camera, sprite rendering, map interface
src/distrealms/app.py       Preview input and real-time drawing loop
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

`task_capacity(player_id)` currently returns total capacity: two slots per capital
and one per standard node. Task scheduling and reservations are not implemented yet.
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
IDs are ignored. Recent history retains the last eight received reports.

At delivery, the route must still belong to the reporting player. If it no longer
does, that report is discarded and old knowledge is retained. Newly generated
reports can use another connected route. Transport currently abstracts the route
into one scheduled delivery rather than moving each message edge by edge.

Random message loss, timeout warnings, signatures, and disguised ownership are
not implemented yet. Ordinary reports currently contain truthful observations;
authentication and hostile reports belong to later milestones.

## Checks

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py --seed 42 --screenshot world.png
```

The screenshot option renders once without opening a window, then exits. Its output
is for visual inspection and is not needed to run the game.

Artwork comes from Kenney's [Hexagon Pack](https://kenney.nl/assets/hexagon-pack),
released under CC0. The selected files and original license are recorded in
[assets/kenney/hexagon-pack/SOURCE.md](assets/kenney/hexagon-pack/SOURCE.md).
