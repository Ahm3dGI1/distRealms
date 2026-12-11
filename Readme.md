# DistRealms

A real-time strategy prototype built with Python and Pygame, inspired by distributed systems. Expand from a capital across a hex map, capture nodes, and spend their compute on operations. Your view of ownership comes from reports that can arrive late or get lost.

This is an early MVP. The main menu offers a match against a bot, a sandbox, two-player testing on the same computer, bot spectating and a world preview. The sandbox has no active opponent. Connections between different computers are not available yet.

## Setup

Requires Python 3.11 or newer and Git. Clone the repo, then install the dependencies in a virtual environment.

On Windows (PowerShell):

```powershell
git clone https://github.com/Ahm3dGI1/distRealms.git
cd distRealms
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

On macOS or Linux, use `python3 -m venv .venv`, then `.venv/bin/python` in place of `.\.venv\Scripts\python.exe` in the commands below. The artwork is included in the repo; no separate download is needed.

## Playing

Run `python main.py` to open the menu. Choose a mode, map size and message-loss setting; leave the seed blank for a random world. Press **Esc** during a single-window game to return to the menu. In a shared test, Esc closes that player window and ends the match; close both player windows to return to the original menu.

**Play vs bot** starts a match against one computer opponent. You are Player 1; the bot receives only its own reports and cannot see through your fog. **Space** pauses both sides and disables orders until resumed. **R** starts a new match with fresh bot memory. To launch directly, use `python main.py --vs-bot`.

You start with a capital, 50 compute, and two task slots. Wait for the first report to reveal nearby ownership, then select an adjacent neutral node and click **Capture**. Grassland and forest can be claimed; water and highlands cannot.

A capture costs 40 compute, takes four seconds, and occupies one task slot. With 50 starting compute, you need to earn more before expanding again. Each ordinary captured node adds 0.25 compute per second (one every four seconds) and another task slot; your capital produces 2 compute per second. Fractional income accumulates without rounding loss. The capture's occupied slot is released only when its completion report reaches the capital.

You can also capture reported enemy nodes. **Fortify** costs 30 compute and gives a node a 30% chance to block each capture, including an attack already underway. Captures still take four seconds. A blocked attempt spends its compute and keeps the slot reserved until its failure report arrives. Incoming attacks are hidden from the defender. Successfully capturing a capital wins immediately and stops the match; use **R** to restart solo, or close and relaunch both shared windows.

Owned nodes generate reports on themselves and their neighbors every two seconds. Each connection takes two seconds to forward a message. Relays bundle reports going along the same connection; losing that transmission drops everything inside it, while other branches can keep reporting. The default loss chance is 10% per transmission. Allow about four seconds for the first capital update.

Fog darkens tiles outside the neighborhood of your reported owned nodes. Previously reported tiles stay dimly visible when that coverage is lost. Fog follows received claims, so it cannot expose a concealed takeover before your reports do.

The small marker on each owned node shows how long ago its last report arrived. Amber means a report is overdue, which alone does not prove failure. Wait budgets account for longer routes. If a capture's completion becomes overdue, select its target and click **Check status**. This costs 5 compute and needs no task slot. The reply can also be lost; another check becomes available after its wait budget expires.

On an enemy non-capital node, **Capture concealed** keeps its former allegiance in the old network's reports and steals half its production. The old owner keeps its task capacity; the attacker gains a foothold without extra slots. Select a reported owned node and use **Cross-check** (10 compute, no slot) to ask another neighboring node for evidence through a route that avoids the suspect. Conflicting evidence enables **Reclaim**. A compromised witness can still lie, and the reply can be lost.

Once a concealed capture is confirmed, select it to choose **Maintain cover** or **Hide expansion**. Cover preserves its former allegiance. Hiding expansion also tells the former owner that adjacent attacker-owned nodes are neutral. The card previews the affected claims; other sources can contradict them. The policy changes only this source's reports, not the defender's whole map or forwarded reports from other nodes.

Reports use per-node signatures and replay checks. These establish their origin, not whether their claims are true. See the [MVP scope](docs/mvp.md) and [gameplay rules](docs/mechanics.md) for the current design.

| Control | Action |
| --- | --- |
| Click a tile | Inspect the node and its available actions |
| Drag | Pan the map |
| Scroll | Zoom around the pointer |
| H | Center on your capital |
| F | Fit the whole map |
| G | Toggle the hex grid |
| L | Open or close the signal log |
| Space | Pause or resume a player-versus-bot match |
| R | Generate a new world in solo mode |
| Esc | Return to the menu; close a shared player window or the menu itself |

To use a fixed map, change its size, or adjust report loss:

```powershell
.\.venv\Scripts\python.exe main.py --seed 42 --radius 9 --message-loss 0
```

Radius ranges from 5 to 20; the default is 9. Loss accepts 0–100 percent. Settings passed without a mode prefill the menu. Use `--vs-bot`, `--sandbox`, `--preview`, `--spectate` or `--test-match` to launch directly, or `--help` for all options. The `--players` option places 2–4 capitals in direct sandbox/preview mode; it does not add AI players. Menu launches use two players.

Two-player capitals have a fixed hex separation for each map size: 7 hexes at radius 5 and 13 at radius 9. Positions still change between worlds; terrain can make the walking route longer.

## Two-player testing

```powershell
.\.venv\Scripts\python.exe main.py --test-match --seed 42
```

This starts a local host and two separate player windows. Each player has their own resources, reports, and actions. Play begins when both connect. Closing either window ends play; the other keeps its last view for inspection. Close both and rerun the command to restart.

For separate launches, run `main.py --host` in one terminal and `main.py --join` in two others, using the same Python executable as above. The default port is 49720; pass the same `--port` to all three commands to change it. The host chooses the map and report-loss settings.

Connections are limited to the same computer. Internet play and reconnection are not supported. Simulated report loss happens inside the game, separately from the connection between windows.

## Watch a bot match

```powershell
.\.venv\Scripts\python.exe main.py --spectate
```

The bots start without enemy locations and explore their reported local frontiers. They pursue an enemy capital only after receiving a report identifying it. They also fortify, investigate suspicious income loss, and recover missing task results. Decisions are spaced three simulated seconds apart. The full-map spectator view gives them no extra information. They use rule-based AI, with no machine-learning model or online service; moves and winners are not predetermined.

In the full-map view, a small diamond marks concealed control: its outline is the actual owner's color and its center is the allegiance being advertised. Thin rings show capture progress; dashed links indicate concealed capture attempts. Select a node for details. These truth-revealing cues are absent from private views.

Use **1** for Bot 1's view, **2** for Bot 2's view, and **3** for the full map, or cycle with **Tab**. **Space** pauses; **[** and **]** change speed from 1x to 8x. The same controls are available as buttons. **L** shows decisions in the full-map view and received reports in a bot's view. **R** starts a fresh map with new capital positions.

For a quick repeatable demonstration:

```powershell
.\.venv\Scripts\python.exe main.py --spectate --seed 42 --radius 5 --speed 2
```

Omit `--seed` to get a new world each launch. You can also start with `--perspective 1` or `--perspective 2`. Spectator mode is read-only and currently supports two bots.

## Development

| Location | Contents |
| --- | --- |
| `src/distrealms/world/` | Hex coordinates, terrain, world generation |
| `src/distrealms/game/` | Simulation, economy, captures, report routing and knowledge |
| `src/distrealms/view/` | Camera, artwork rendering, player interface |
| `src/distrealms/multiplayer/` | Local host, client, messages, two-window launcher |
| `src/distrealms/cli.py` | Launch options and validation |
| `src/distrealms/app.py` | Window setup, input, game loop |
| `tests/` | Simulation, networking, and interface tests |
| `tools/playtest.py` | Autonomous bot matches and economy checks without a game window |

The simulation runs independently of Pygame at ten ticks per second. Gameplay costs and timings live in [MatchRules](src/distrealms/game/rules.py).

Run the tests:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Shared test scenarios live in `tests/support.py`. Individual modules can also run directly, for example `python -m unittest tests.test_recovery`.

For formatting, lint and coverage checks, install `requirements-dev.txt`, then run:

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m coverage run -m unittest discover -s tests
.\.venv\Scripts\python.exe -m coverage report
```

Run the same bots without a window and print match results:

```powershell
.\.venv\Scripts\python.exe -m tools.playtest --seeds 7 42 105 --loss 10
```

This runner uses the normal opponent policy and does not prescribe moves or winners. Scripted presenter demos and recordings stay in ignored local files; they are not part of `main`.

For a single rendered frame without opening a window:

```powershell
.\.venv\Scripts\python.exe main.py --seed 42 --screenshot world.png
```

## Artwork

The game uses **World Map Hex Tiles** by Ross McConnell / 2-Minute Tabletop under **CC BY-NC 4.0**. The included artwork is for non-commercial use; commercial use requires separate permission. See the [asset notes](assets/world-map/SOURCE.md) for the source and adaptations.

