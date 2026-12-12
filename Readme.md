# DistRealms

A real-time strategy MVP built with Python and Pygame, inspired by distributed systems. Expand from a capital, capture nodes, and spend their compute on operations. Your view of ownership comes from reports that can arrive late, get lost, or contain lies from a compromised node.

The [write-up](docs/write-up.md) explains the idea through a gameplay encounter. The [gameplay reference](docs/gameplay.md) covers action costs, reports, and recovery.

## Setup

Requires Python 3.11 or newer and Git. The artwork is included; no separate download is needed.

Clone the repo:

```sh
git clone https://github.com/Ahm3dGI1/distRealms.git
cd distRealms
```

On Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

On macOS or Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

The examples below use the Windows virtual environment. On macOS or Linux, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

## Playing

The main menu offers a match against a bot, a sandbox, two-player testing on the same computer, bot spectating, and a world preview. The sandbox has no active opponent. Choose a mode, map size, and message-loss setting; leave the seed blank for a random world.

You start with a capital, 50 compute, and two task slots. Wait about four seconds for the first report, then select an adjacent neutral node and click **Capture**. A capture costs 40 compute and takes four seconds. Its task slot remains occupied until the completion report reaches your capital. Capture the opposing capital to win.

In **Play vs bot**, you are Player 1. The opponent receives only its own reports and must explore to find you. Bots use fixed decision rules, with no machine-learning model or online service.

| Control | Action |
| --- | --- |
| Click a tile | Inspect it and choose an action |
| Drag / scroll | Pan / zoom |
| H / F | Find your capital / fit the map |
| G | Toggle the hex grid |
| L | Toggle the signal log |
| Space | Pause or resume a bot match or spectator session |
| R | Start a new world in a single-window mode |
| Esc | Return to the menu; close a shared player window or the menu itself |

Use `--help` for launch options. The direct modes are `--vs-bot`, `--sandbox`, `--preview`, `--test-match`, and `--spectate`. Map radius ranges from 5 to 20, with a default of 9; message loss accepts 0–100 percent, with a default of 10.

## Two-player testing

```powershell
.\.venv\Scripts\python.exe main.py --test-match --seed 42
```

This starts a local host and two player windows. Each player has their own resources, reports, and actions. Play begins when both connect. Closing either window ends the match; close both to return to the launching menu, or rerun the command if launched directly.

For separate launches, run `main.py --host` in one terminal and `main.py --join` in two others, using the same Python executable. The default port is 49720; pass the same `--port` to all three commands to change it. The host chooses the map and report-loss settings.

Connections are limited to one computer. Internet play and reconnection are not supported. Simulated report loss is separate from the connection between windows.

## Watching bots

```powershell
.\.venv\Scripts\python.exe main.py --spectate --seed 42 --radius 5 --speed 2
```

The two bots play autonomously; moves and winners are not predetermined. Spectator mode is read-only. Omit `--seed` for a new world each launch.

Use **1** for Bot 1's reported view, **2** for Bot 2's view, and **3** for the full map, or cycle with **Tab**. The full-map view reveals actual ownership without giving the bots extra information. **Space** pauses; **[** and **]** change speed from 1x to 8x. **L** shows decisions in the full-map view and received reports in a private view. The [gameplay reference](docs/gameplay.md#spectator-markers) explains the map markers.

## Development

The node network runs inside one simulation at ten ticks per second. The two-player host uses localhost TCP to serve each player's view. Gameplay costs and timings live in [MatchRules](src/distrealms/game/rules.py).

| Location | Contents |
| --- | --- |
| `src/distrealms/world/` | Hex coordinates, terrain, and world generation |
| `src/distrealms/game/` | Economy, captures, reports, security, and bots |
| `src/distrealms/view/` | Camera, artwork, and player interface |
| `src/distrealms/multiplayer/` | Local host, clients, and two-window launcher |
| `src/distrealms/app.py`, `src/distrealms/cli.py` | Game loop and launch options |
| `tests/` | Simulation, networking, and interface checks |
| `tools/playtest.py` | Bot matches without a game window |

Run the tests after installing `requirements.txt`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

Tests are grouped under `tests/` by area: `game`, `reporting`, `multiplayer`, `view`, `app`, and `world`. Shared scenarios stay in `tests/support.py`. To run one group or module:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests/reporting -t .
.\.venv\Scripts\python.exe -m unittest tests.game.test_captures
```

For formatting and lint checks:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

Run autonomous matches and print results without opening a window:

```powershell
.\.venv\Scripts\python.exe -m tools.playtest --seeds 7 42 105 --loss 10
```

The write-up's prepared encounter illustrates the mechanics; it is separate from the autonomous bot policy. Local presenter scripts and recordings are excluded from the repo.

## Artwork

**World Map Hex Tiles** by Ross McConnell / 2-Minute Tabletop is included under **CC BY-NC 4.0** for non-commercial use. See the [asset notes](assets/world-map/SOURCE.md) for the source, license, and adaptations.

