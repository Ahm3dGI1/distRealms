# DistRealms

A real-time strategy game inspired by distributed systems.

The window currently shows a world generator and map viewer. A separate match
foundation handles ownership, simulation time, and compute. Capture, AI, and online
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

On macOS/Linux, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

## Map controls

- Drag with the mouse to pan; scroll to zoom around the pointer.
- Click a tile to inspect it, or a player in the sidebar to find their capital.
- **R** generates a new seed; **F** fits the map; **G** toggles the grid.
- **Esc** closes the viewer.

The default hexagonal world has 271 tiles. Terrain forms regions rather than being
randomized independently for each tile. Grass and forest are traversable; water
and highlands are not. Small disconnected land areas are removed.

Capitals are randomly placed on connected land with at least four open neighbors,
at least ten other tiles reachable within two steps, and a walking distance of at
least the map radius between starts. Nearby expansion space differs by at most
three tiles. These checks reduce bad starts; economic and combat balance still
need playtesting.

Radius can be 5–20 and the preview can place 2–4 capitals. The whole map is visible
for generation checks. This is not yet the limited-information view of a match.

## Project layout

```text
assets/kenney/hexagon-pack/  Terrain and castle sprites, license, source
src/distrealms/world/       Hex coordinates, terrain model, generator
src/distrealms/game/        Match state, fixed-step clock, compute rules
src/distrealms/view/        Camera, sprite rendering, map interface
src/distrealms/app.py       Preview input and real-time drawing loop
tests/                     World, camera, clock, and economy checks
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
This backend is not connected to the preview; player-specific reporting comes next.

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
