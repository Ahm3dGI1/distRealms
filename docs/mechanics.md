# Gameplay rules and validation

Current checkpoint: 2026-12-08. These are implemented rules, with provisional costs and timings in `MatchRules`. The main menu is deferred. Normal play starts through `main.py`; two-player play uses `--test-match`, and autonomous spectator matches use `--spectate`.

Two-player generation now uses an exact geometric separation of `max(6, floor(1.5 * radius))` hexes between capitals. This is 7, 10, and 13 hexes at radii 5, 7, and 9 respectively. Terrain routes may be longer. Placement still varies with the seed and retains connected-land and expansion-space checks. The existing walking-distance rules for 3-4 starting capitals remain unchanged. Seeds can produce different worlds from older versions after this placement change.

## Captures and defense

| Action | Cost | Task slots | Timing |
| --- | --- | --- | --- |
| Capture / reclaim | 20 compute | 1 until confirmation | 4 seconds, plus reported fortification |
| Capture concealed | 20 compute | 1 until confirmation | Same as an open capture |
| Fortify | 30 compute | None | Immediate protection; adds 4 seconds to captures |
| Check status | 5 compute | None | Reply takes normal route delay and can be lost |
| Cross-check | 10 compute | None | Reply takes normal route delay and can be lost; 8-second request cooldown |

Captures use a neighboring node reported as owned. The launching node must actually remain controlled throughout the operation. A stale claim can therefore lead to paid work that fails. Orders do not provide a free ownership check before starting.

Each capture records the target's expected owner. If that owner changes before completion, the attempt fails without overwriting the newer owner. Losing the launch node also stops the work. Started captures are not refunded. Simultaneous results resolve in operation-ID order.

Fortification is a single level. It applies to a capture already underway, but does not announce that attack to the defender. The attacker's displayed finish time is an estimate based on its report when the order started; new protection can leave it awaiting a result longer. Open capture removes fortification. Concealed capture preserves it so its disappearance cannot expose the takeover.

A fortification order sent to a secretly lost node spends compute but has no effect. The command response does not reveal the compromise. Confirmation of ordinary owned-node defenses arrives in subsequent reports.

Capturing any capital ends the match immediately, even if its completion report has not arrived. The first valid capital result wins; later operations on that tick do not resolve. Income and the simulation clock stop. Both shared clients receive the result and disable actions. Solo restart uses **R**; shared restart currently requires closing both windows and launching again.

## Concealed control and accounting

Choose open or concealed capture when issuing the order. Only enemy non-capital nodes can be concealed. This first version has one concealment behavior rather than an editor for arbitrary false reports.

A concealed node has an actual controller and a former allegiance. It remains connected to the former owner's logical reporting network and continues advertising that allegiance there. The attacker receives its own reports and can launch further adjacent captures from the foothold. Routine ownership observations repeat the advertised claim; a cross-check uses a separate observation path.

By default, half of that node's production goes to the attacker and half remains with the former owner. Other nodes' production is unaffected, including nodes whose reporting routes pass through the foothold. The defender sees lower total income without a notification identifying its cause.

The former owner retains the concealed node's task-capacity allocation. The attacker receives no additional slots until it takes a node openly. This is an explicit MVP abstraction: capacity is a player's scheduling budget, not a detailed assignment of individual workers. No node grants both players its full capacity. Existing reservations can exceed remaining capacity after open territory loss; new work waits for capacity to become available.

Balances stay integer-valued. Fractional production is carried exactly between simulation ticks, including when ownership or the split changes. A confirmed capture releases only its own reservation, once. Deception currently cannot forge completion outcomes or manufacture capacity.

## Information and investigation

Terrain is public. Ownership, defenses, and enemy capitals become known through reports. Automatic reports originate every two seconds, follow shortest logical owned paths, and take half a second per edge with a half-second minimum. Each generated report has a seeded 10% loss chance by default. Its complete return journey is scheduled as one delivery rather than simulated packet by packet.

Fog is a presentation of reported coverage. A reported owned node lights its own hex and its six neighbors. Unknown areas receive a strong dark overlay; previously reported tiles outside coverage receive a lighter overlay. Received ownership loss can shrink coverage without erasing old observations. Actual hidden ownership never determines fog, including in bot perspectives. Public terrain remains inspectable; this is darkening rather than complete terrain concealment.

Node markers measure time since receipt from that source, separately from the observation timestamps inside the report. Eight seconds without a receipt raises suspicion. Timeouts do not prove a crash, capture, or malicious source and do not release reservations. Check status asks the original launch node for its stored result without repeating the capture.

Cross-check selects another reported owned node adjacent to the target. The return path must reach the capital without passing through the target. If no such witness and route exist, the command explains that and does not charge. Expanding another connected path can make an investigation possible.

An honest witness reports the target's actual controller at the time of inspection. A compromised witness can repeat the concealed allegiance. Its identity is retained, so two messages from the same source do not become independent evidence merely because they took different paths.

Evidence arrives through the same delayed, lossy transport. The card shows its age, witness, and whether it conflicts with routine ownership reports. It does not silently replace those reports or declare the witness infallible. Lost replies remain uncertain; the player can request another check after the cooldown.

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

The bots think once per three simulated seconds while the match advances in fixed 100 ms steps. Investigation requests are rate-limited so they do not consume every decision. They recover overdue results, with priority when all slots are held. Speed changes simulation time, and pausing does not accumulate catch-up time. Bot behavior is independent of render frame rate and spectator perspective.

In spectator mode, `1`, `2`, and `3` select either private view or the actual full map. The full map shows active attack links and a bot decision log. Private views show only that bot's reports, fog, and operations. Spectators cannot capture, fortify, investigate, or verify on a bot's behalf. `Space` pauses, brackets change speed, and `R` generates a new match. The bots are baseline heuristic opponents, not a learned or optimal policy; human-versus-bot mode remains unimplemented.

Full-map concealed nodes have a small diamond with the controller's color on its outline and the former allegiance at its center. Ongoing captures have a thin progress ring; concealed attempts use dashed links. These markers show actual state only in the full-map spectator view. Private perspectives never use this information. No extra labels are placed on every hex; the selected-node card explains concealed ownership in words.

The terminal interruption shown as `KeyboardInterrupt` is now handled as a clean exit from the game loop, with Pygame cleanup. A local rendering check at 1280 x 800 averaged roughly 5 ms per warm frame on a radius-5 test; this is a measurement on the development machine, not a performance guarantee.

Current validation: 154 tests pass, including clean interruption, fixed capital gaps across multiple map sizes and seeds, frontier-only exploration goals, and concealed-marker privacy. With the new placement and slower exploration, radius-5 seeds 7, 42, and 105 finished at 98, 83, and 68 simulated seconds and reached first contact at 40, 45, and 27 seconds. Headless runs check non-negative integer balances and conservation of production. Earlier measurements from the old placement and direct-exploration policy are no longer representative. Automated bots still move faster than human players; these are demonstration results, not balance targets.

Earlier validation from the 2026-11-21 checkpoint, using the previous scripted test policy:

- 132 tests pass, including source loss, simultaneous capital attacks, hidden information, fortification during attacks, exact fractional accounting, signed lies, tampering, replay rejection, lost inspection replies, and reclamation.
- Real loopback host/client tests cover conceal, cross-check, reclaim, fortify, and victory, including private evidence and disabled actions after completion.
- Two separate headless Pygame processes clicked through concealed capture, cross-check, reclaim, and fortify. Both received completion confirmations. The reclaimed node ended openly owned and fortified.
- Enemy actions and contradictory-evidence cards were rendered and inspected at 800 x 600. Existing layout checks cover larger window sizes.
- Three radius-9 runs with 10% loss reached contact at 42, 82, and 55 simulated seconds for seeds 7, 42, and 105. All ran for 300 seconds without an economy invariant failure; none finished within that limit.
- A radius-5 run with seed 42 and 40% loss finished at 36 simulated seconds with a winner, one concealed attempt, six status checks, and eight cross-checks. Repeating it produced identical metrics.

These scripts make fast, repetitive decisions. They exercise mechanics but do not establish that matches are fun or balanced. In particular, small maps can end quickly and larger maps can become prolonged territory contests. The 15-20 minute design target still needs human playtesting. Default economy and timing values have not been stretched just to force that duration.

## Candidate mechanics for the next iteration

These are proposals, not implemented features. Each should introduce a decision with a visible cost or limitation.

| Mechanic | Distributed-systems idea | Decision it could add |
| --- | --- | --- |
| Quarantine | Fault isolation | Cut a suspect node's reporting links, accepting that honest nodes behind it may also go silent. |
| Freshness challenge | Nonces and bounded-age evidence | Pay for a reply tied to a new request; distinguish a delayed old claim from an answer to the current question. |
| Multiple witnesses | Independent observations and fault thresholds | Seek more than one origin and compare conflicts. A majority is only useful under an explicit bound on compromised witnesses. |
| Redundant delivery | Multipath routing and idempotence | Spend extra compute to send the same signed result through another path. This improves delivery chances but does not create another witness. |
| Re-key after recovery | Credential revocation | Replace a recovered node's credentials so old signed traffic cannot act as newly authorized evidence. |
| Frontier probe | Bounded discovery through message passing | Ask a reachable frontier node for a wider, delayed scan. Gain map information without revealing the whole map instantly. |
| Ownership epochs | Fencing stale work | Tie orders to a node's control generation so work from before a takeover cannot resume after a later recovery. |

Quarantine and freshness challenges are the strongest next candidates for security and recovery. A frontier probe would add a clearer exploration choice. Different production-node classes remain a separate later feature; research, arbitrary false-report editing, and capital elections are still deferred.
