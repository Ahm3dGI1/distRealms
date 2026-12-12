# DistRealms MVP

Revised scope, 2026-12-11.

A real-time game about expanding a network, secretly taking over nodes, and deciding which reports to trust. Compute pays for actions; there are no armies. The game is a centralized simulation inspired by distributed systems.

## The match loop

1. Start with a randomly positioned capital and expand into reported neutral territory.
2. Capture enemy nodes openly or secretly.
3. Use a concealed node to siphon compute and manipulate its local map reports.
4. Notice income changes, missing reports, or contradictory evidence.
5. Cross-check a suspect through a different neighboring source, then attempt reclamation.
6. Capture the opposing capital to win.

## Deception

After the concealed capture's completion reaches the attacker, its card offers two free reporting policies:

| Policy | What the former owner is told |
| --- | --- |
| Maintain cover | The source still belongs to the former owner. Neighbor claims use the normal reporting rules. |
| Hide expansion | The source still belongs to the former owner, and its adjacent attacker-controlled nodes are reported as neutral. |

The attacker controls this source's claims about itself and its immediate neighbors. There is no arbitrary map editor. Other sources can report conflicting information, and signed reports being forwarded from other origins remain unchanged. The preview uses the attacker's latest received information.

Only that node's production is split, initially 50/50. The former owner retains its task-capacity allocation; the attacker gains a launch point but no extra slots. Deception cannot invent compute or forge task completion.

## Delayed messaging

Nodes generate reports every two seconds. A report passes through actual relay steps, taking two seconds per connection. For example, `5 -> 4 -> 3 -> 2 -> capital` takes eight seconds of travel after generation. Capital-local delivery has a two-second minimum, so its first periodic update normally arrives at four seconds.

Relays bundle reports sharing their next connection. Losing `5 -> 4` loses that leaf's report; losing a bundle sent by `4 -> 3` can lose reports from both 4 and 5. Other branches remain independent. Later reports can restore updates; a lost transmission does not change ownership.

The source identity, observation time, and signature stay attached through relays. A forwarded copy is not another witness. Once the pipeline fills, updates can arrive every two seconds while still describing an older state. Markers show receipt age, and the signal log also shows travel time.

Timeouts mean missing evidence, not proof of failure. First-report and action wait budgets allow for estimated longer routes. Reservations remain held until completion is received; paid status recovery requests the existing result rather than running the capture again.

## Discovery

Cross-check is the one investigation action for this MVP. It costs compute but no task slot and asks a different adjacent source for evidence through a route avoiding the suspect. If no independent source and route are available, the command explains that and does not charge.

An honest witness can expose a takeover; another compromised witness can lie. Evidence remains separate from ordinary map claims and shows its source and age. Conflicting evidence enables reclamation but does not guarantee that the evidence is correct or still current.

A more expensive direct-inspection action is deferred unless playtesting shows that players repeatedly have no workable discovery or recovery path.

## Existing support kept in scope

- One fortification level with a 30% chance to block a capture, and immediate victory when a capital capture succeeds.
- Seeded hex maps, fixed two-player capital separation, and fog based on reported coverage.
- Message loss, heartbeats, timeouts, status recovery, signatures, and duplicate handling beneath the main loop.
- Two-window local multiplayer testing and read-only bot spectating.

## Deferred

Quarantine, quorum voting, consensus, leader election, key-management gameplay, research, broad sabotage, and arbitrary false-report editing are not MVP requirements. Different production-node classes, human-versus-bot play, and internet multiplayer also remain later work.

The core mechanics are implemented, but this is not yet a finished standalone game. The main menu selects a sandbox, two-window testing, bot spectating or a world preview. Sandbox play has no active opponent; two-window testing and bot spectating exercise the opposed loop.

Playtest acceptance should focus on whether players can understand stale versus missing information, find a workable investigation/recovery path, and gain a useful advantage from concealment. Match pacing, investigation workload, and whether a second discovery action is necessary still need human evaluation. A scripted demonstration explains the mechanics but does not establish those outcomes.
