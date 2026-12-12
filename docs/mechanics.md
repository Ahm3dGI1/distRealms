# Gameplay rules and validation

Current checkpoint: 2026-12-12. The reduced MVP is defined in [mvp.md](mvp.md). These are implemented rules, with provisional costs and timings in `MatchRules`. `main.py` opens the main menu, with mode, seed, map-size and message-loss settings. Direct launches use `--vs-bot`, `--sandbox`, `--preview`, `--test-match` or `--spectate`. Esc returns to the menu in single-window modes. Shared player windows close on Esc, ending that test; the launching menu returns once both windows close.

Two-player generation now uses an exact geometric separation of `max(6, floor(1.5 * radius))` hexes between capitals. This is 7, 10, and 13 hexes at radii 5, 7, and 9 respectively. Terrain routes may be longer. Placement still varies with the seed and retains connected-land and expansion-space checks. The existing walking-distance rules for 3-4 starting capitals remain unchanged. Seeds can produce different worlds from older versions after this placement change.

## Captures and defense

| Action | Cost | Task slots | Timing |
| --- | --- | --- | --- |
| Capture / reclaim | 40 compute | 1 until confirmation | 4 seconds; fortified targets can block the attempt |
| Capture concealed | 40 compute | 1 until confirmation | Same as an open capture |
| Fortify | 30 compute | None | Immediate protection; 30% chance to block each capture |
| Check status | 5 compute | None | Reply takes normal route delay and can be lost |
| Cross-check | 10 compute | None | Reply takes normal route delay and can be lost; Route-aware request cooldown, at least 8 seconds |

Captures use a neighboring node reported as owned. The launching node must actually remain controlled throughout the operation. A stale claim can therefore lead to paid work that fails. Orders do not provide a free ownership check before starting.

When several reported-owned neighbors are available, the first in coordinate order is selected as the launch source. The player cannot currently choose a different source.

Each capture records the target's expected owner. If that owner changes before completion, the attempt fails without overwriting the newer owner. Losing the launch node also stops the work. Started captures are not refunded. Simultaneous results resolve in operation-ID order.

Fortification is a single level. It gives each capture a 30% chance of failure instead of adding time: the operation still resolves after four seconds. Defense is checked once at resolution, including fortification installed while the capture was underway. Open captures, concealed captures, reclamation and capital attacks use the same rule. A blocked attack spends its compute and keeps its task slot until the failure report arrives. Ownership and existing concealment remain unchanged, and a blocked capital attack does not end the match.

Capture rolls use a seeded random stream separate from report loss. A status check resends the stored outcome; it does not roll again. The attacker sees a chance based on its received fortification report, which may be stale. Incoming attacks remain hidden from the defender. A successful open capture removes fortification; a successful concealed capture preserves it so its disappearance cannot expose the takeover.

A fortification order sent to a secretly lost node spends compute but has no effect. The command response does not reveal the compromise. Confirmation of ordinary owned-node defenses arrives in subsequent reports.

Capturing any capital ends the match immediately, even if its completion report has not arrived. The first valid capital result wins; later operations on that tick do not resolve. Income and the simulation clock stop. Both shared clients receive the result and disable actions. Solo restart uses **R**; shared restart currently requires closing both windows and launching again.

## Concealed control and accounting

An ordinary node produces 0.25 compute per second; a capital still produces 2 per second. Fractional income is carried exactly between ticks and only whole compute is added to the spendable balance. A concealed ordinary node splits its production into 0.125 per second for each player at the default 50% siphon rate.

Choose open or concealed capture when issuing the order. Only enemy non-capital nodes can be concealed. After confirmation, the attacker can choose Maintain cover or Hide expansion on the node card. Both preserve the source's advertised former allegiance. Hide expansion additionally reports adjacent attacker-controlled nodes as neutral, omitting their capital/defense details from that source's false claim. Other neighbors follow the normal claim rules. There is no arbitrary false-report editor.

The controls and their preview are private to the attacker and follow received knowledge. Their presence does not provide an immediate ownership probe after an unreported loss. Changing policy does not alter already signed messages or reports originating elsewhere. It is a free outward order, with no task-slot cost; outward command travel remains outside the MVP.

A concealed node has an actual controller and a former allegiance. It remains connected to the former owner's logical reporting network and continues advertising that allegiance there. The attacker receives its own reports and can launch further adjacent captures from the foothold. Routine ownership observations repeat the advertised claim; a cross-check uses a separate observation path.

By default, half of that node's production goes to the attacker and half remains with the former owner. Other nodes' production is unaffected, including nodes whose reporting routes pass through the foothold. The defender sees lower total income without a notification identifying its cause.

A concealed takeover preserves the existing task-capacity allocation, initially the former owner's. A further concealed counter-takeover also leaves that allocation unchanged. The attacker receives no additional slots until it takes a node openly. This is an explicit MVP abstraction: capacity is a player's scheduling budget, not a detailed assignment of individual workers. No node grants both players its full capacity. Existing reservations can exceed remaining capacity after open territory loss; new work waits for capacity to become available.

Balances stay integer-valued. Fractional production is carried exactly between simulation ticks, including when ownership or the split changes. A confirmed capture releases only its own reservation, once. Deception currently cannot forge completion outcomes or manufacture capacity.

## Information and investigation

Terrain is public. Ownership, defenses, and enemy capitals become known through reports. Automatic reports originate every two seconds and follow shortest logical owned paths. Each connection takes two seconds, scheduled as an actual relay transmission. A four-edge route takes eight seconds after generation. Capital-local reports have a two-second minimum delivery step; the first periodic capital update therefore normally arrives at four seconds.

On arrival at an intermediate relay, original signed reports join that relay's outgoing batch for the same recipient and next connection. The relay's new observations can share that batch. The default seeded loss chance is 10% per transmission, so one dropped bundle can affect several origins. Other branches and transmissions remain independent. Delivery frequency and age are separate: a filled pipeline can deliver every two seconds while carrying information several hops old.

The current sender and receiver must remain logically connected when a hop arrives. Breaking an earlier link after the report has already passed it does not erase the report. New periodic reports can choose a newly available route; existing in-flight reports do not dynamically reroute. A report retains its original source, route, timestamps, and signature throughout forwarding.

Fog is a presentation of reported coverage. A reported owned node lights its own hex and its six neighbors. Unknown areas receive a strong dark overlay; previously reported tiles outside coverage receive a lighter overlay. Received ownership loss can shrink coverage without erasing old observations. Actual hidden ownership never determines fog, including in bot perspectives. Public terrain remains inspectable; this is darkening rather than complete terrain concealment.

Node markers measure time since receipt from that source, separately from the observation timestamps inside the report. Eight seconds without a receipt raises suspicion once a source has been heard from. Before its first receipt, the budget is at least the estimated transit time plus one generation interval. These estimates use reported ownership, not hidden actual topology. Operation completion and query budgets similarly allow the larger of the normal eight-second budget or estimated transit plus one interval. Timeouts do not prove a crash, capture, or malicious source and do not release reservations. Check status asks the original launch node for its stored result without repeating the capture.

If the original source has no return route, a status check cannot deliver that result. There is currently no abandon or alternate-source recovery action, so the reservation can remain held indefinitely.

Cross-check selects another reported owned node adjacent to the target. The return path must reach the capital without passing through the target. If no such witness and route exist, the command explains that and does not charge. Expanding another connected path can make an investigation possible.

The first eligible witness in coordinate order is selected automatically. A retry does not deliberately choose a different witness, so it can consult the same compromised source again even when another neighbor is available.

An honest witness reports the target's actual controller at the time of inspection. A compromised witness can repeat the concealed allegiance. Its identity is retained, so two messages from the same source do not become independent evidence merely because they took different paths.

Evidence arrives through the same delayed, lossy transport. The card shows its age, witness, and whether it conflicts with routine ownership reports. It does not silently replace those reports or declare the witness infallible. Lost replies remain uncertain; the player can request another check after the cooldown.

Ordinary map claims have different handling: each tile retains one observation, with an equal or newer observation timestamp replacing the previous claim. Conflicting routine sources are not retained as a separate comparison. Routine neighbors repeat a concealed target's advertised allegiance; an honest paid cross-check is the action that can report its actual controller.

Contradictory evidence allows a capture attempt against a node still reported as owned. Reclaim uses the normal cost, launch, defense, and confirmation rules; stale or false evidence can cause a failed attempt. A confirmed reclaim clears older evidence and its pending-request marker. It does not turn old evidence into permanent knowledge of the current state.

## Authentication

Every node has an Ed25519 key pair generated for the match. Reports are signed at their origin using the standard `cryptography` implementation. The signature covers the recipient, ID, route, observations, operation results, and cross-check evidence. The capital checks it before accepting a delivery. Altered payloads, wrong signing keys, and claims attributed to a different origin are rejected. The signal log shows the recipient's invalid-signature count.

Capture retains that node's credentials. A compromised node can sign its own lie; it cannot impersonate an uncompromised neighbor. Verification establishes origin and integrity, not truth, availability, or freshness. The implementation follows the library's [Ed25519 signing and verification API](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/).

Ordering checks track IDs per recipient, source, and stream. Routine status, individual operation results, and checks of individual targets have separate streams. A newer heartbeat therefore cannot suppress an older completion for a different operation. Replayed or superseded messages do not refresh receipt timers. An unseen delayed first delivery remains possible; absolute freshness limits are not implemented.

Keys and verification live inside the authoritative simulation. Private keys are never sent to clients. This models in-game report security; it does not add encrypted connections, account authentication, or independent client verification of a remote host. There is no general tampering interface yet; controlled tests inject altered and replayed reports.

## Validation

Run these from the repository root after installing `requirements.txt`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tools.playtest --seeds 7 42 105 --radius 9 --loss 10 --seconds 300
```

The runner uses the same autonomous bots as spectator mode. Each bot receives only its own `PlayerView`, public terrain, and public production rules. Before an enemy capital is reported, it scores reported frontier candidates for nearby unexplored land with seeded variation. It no longer selects a far-away unexplored goal or an opposing direction based on its starting position. A reported enemy capital becomes a navigation goal only after that report arrives. The bot also prioritizes reclamation, fortifies its capital, and checks suspicious income loss. The controller alternates which bot orders first each decision tick and submits actions through the normal Match API. No move list, hidden capital lookup, or predetermined winner is used.

The bots think once per three simulated seconds while the match advances in fixed 100 ms steps. Investigation requests are rate-limited so they do not consume every decision. They recover overdue results, with priority when all slots are held. With free slots, recovery decisions are spaced at least nine seconds apart so they can keep expanding. Speed changes simulation time, and pausing does not accumulate catch-up time. Bot behavior is independent of render frame rate and spectator perspective.

Player-versus-bot mode uses the same policy for Player 2 and the ordinary player view for the human. The opponent receives only its own `PlayerView` and public terrain. Space pauses both sides and disables player commands; R recreates both the match and the bot's decision memory. The human cannot switch to an omniscient or opposing perspective.

In spectator mode, `1`, `2`, and `3` select either private view or the actual full map. The full map shows active attack links and a bot decision log. Private views show only that bot's reports, fog, and operations. Spectators cannot capture, fortify, investigate, or verify on a bot's behalf. `Space` pauses, brackets change speed, and `R` generates a new match. The bots are baseline heuristic opponents, not a learned or optimal policy; human-versus-bot mode remains unimplemented.

Full-map concealed nodes have a small diamond with the controller's color on its outline and the former allegiance at its center. Ongoing captures have a thin progress ring; concealed attempts use dashed links. These markers show actual state only in the full-map spectator view. Private perspectives never use this information. No extra labels are placed on every hex; the selected-node card explains concealed ownership in words.

The terminal interruption shown as `KeyboardInterrupt` is now handled as a clean exit from the game loop, with Pygame cleanup. A local rendering check at 1280 x 800 averaged roughly 5 ms per warm frame on a radius-5 test; this is a measurement on the development machine, not a performance guarantee.

Current validation: 214 tests pass, including exact quarter-node production and eighth-node siphoning, including player-versus-bot private views and pause/restart, the higher capture cost's affordability, menu navigation and session cleanup, one-time defense rolls, lost-result recovery without rerolling, and delivery of defended outcomes between real local clients. Earlier scenarios cover forwarding, bundled branch loss, long-route wait budgets, policy privacy, signatures and independent discovery. Two separate Pygame clients also completed concealment, hiding expansion, cross-check, reclaim, and fortification using the production two-second hops.

Headless runs exercise several seeds under the new forwarding rules. Some finish while others remain contested at the time limit; completion is not forced. The runner checked integer non-negative balances and production conservation. Results are demonstrations, not balance targets; older benchmarks from the whole-route delivery model are obsolete.

Human playtesting is still needed for pacing, recovery workload, and the availability of independent witnesses. No fixed outcome or forced victory is inserted to make bot demonstrations finish.

## MVP boundary

The next work is playtesting the expansion/deception/discovery loop, not adding more DS systems. Quarantine, freshness challenges, quorum mechanics, credential rotation, redundant delivery, and frontier probes are deferred. A second, more expensive direct inspection is only a candidate if cross-checking repeatedly leaves players stuck. See [mvp.md](mvp.md) for the agreed scope.
