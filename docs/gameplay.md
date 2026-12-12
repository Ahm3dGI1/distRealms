# Gameplay reference

See the [README](../Readme.md) for setup, launch modes, and controls. The [write-up](write-up.md) follows an encounter and explains the distributed systems ideas.

## Compute and actions

You start with 50 compute and two task slots. Your capital produces 2 compute per second. Each ordinary owned node produces 0.25 per second and adds one slot. Fractional income accumulates toward the next whole compute.

Grassland and forest can be captured; water and highlands cannot. Captures start from an adjacent node reported as yours.

| Action | Compute | Task slots | Effect |
| --- | --- | --- | --- |
| Capture / Reclaim | 40 | 1 until confirmation | Takes four seconds; a fortified target can block it |
| Capture concealed | 40 | 1 until confirmation | Same timing, while preserving the node's former allegiance |
| Fortify | 30 | None | One level; 30% chance to block each capture |
| Cross-check | 10 | None | Request evidence from another node |
| Check status | 5 | None | Request the stored result of an overdue capture |

Failed captures spend their compute. Stale reports, losing the launch node, or a target changing hands during the attempt can cause failure. The launch source is chosen automatically.

Fortification is checked when the capture finishes, including defense added during the attempt. It changes the chance of success, not the four-second duration. A blocked attack keeps its slot reserved until the failure report arrives. Incoming attacks are hidden from the defender.

A successful capital capture ends the match immediately, before its completion report arrives.

## Reports and fog

Nodes generate reports about themselves and their neighbors every two seconds. Each connection takes two seconds to forward them. A report three connections away arrives six seconds after generation. Allow about four seconds for the first capital update.

Relays bundle reports sharing a connection. With the default 10% loss per transmission, several sources can miss an update together while another branch keeps reporting.

Terrain is public. Ownership, defenses, and enemy capitals come through reports. Your reported owned nodes illuminate themselves and their neighbors. Older observations remain dimly visible after coverage is lost. A concealed takeover can therefore leave a node looking friendly.

The small node marker measures time since the last report **arrived from that source**. Its contents can be older. Amber means overdue, not confirmed capture or failure. Initial report waits and action timeouts allow for longer routes.

Reports have signatures and replay checks. These identify their origin and reject altered or repeated messages; a compromised source can still sign its own lie.

## Concealed nodes

Only enemy non-capital nodes can be captured concealed. Half of that node's production goes to the attacker and half remains with the former owner. Other nodes' income is unaffected. The former owner keeps its task capacity; the attacker gains a launch point without extra slots.

After the concealed capture is confirmed, the attacker can choose either free policy:

| Policy | What the former owner is told |
| --- | --- |
| Maintain cover | The node still belongs to the former owner |
| Hide expansion | The same, plus adjacent attacker-owned nodes appear neutral in this source's reports |

The policy affects only this node's claims. It does not rewrite forwarded reports from other sources or messages already in transit. Other sources can contradict its neighboring claims.

A Fortify order sent to a secretly lost node still spends compute but has no effect. It does not expose the compromise.

## Investigation and reclaiming

Select a reported owned node and use **Cross-check** to investigate it. The game chooses another reported owned neighbor as a witness. That witness needs a return route to the capital that avoids the suspect. If no witness or route is available, the request explains why and does not charge. Expanding another connected route can make a check possible.

An honest witness reports the target's actual controller. A compromised witness can lie. Evidence shows its source and age, separately from ordinary ownership reports. Routine neighbor reports can repeat a concealed node's advertised allegiance; they do not automatically expose it.

Conflicting evidence enables **Reclaim**, using the normal capture cost, timing, and defense rules. Evidence can be stale or false, so it does not guarantee success. Confirmation clears the older evidence.

A lost inspection reply leaves the result uncertain. You can retry after the request's wait budget expires, but automatic witness selection can choose the same source again.

## Missing completion reports

A finished capture holds its task slot until the capital receives its result. If it becomes overdue, select the target and use **Check status**. This requests the existing result without running the capture again.

The reply follows the reporting network and can also be lost. Retry becomes available after its wait budget expires. Receiving both the original and recovery replies confirms the action only once.

If the original result source becomes unreachable, the slot can remain reserved indefinitely. Alternate-source recovery and abandoning a reservation are not available in this MVP.

## Spectator markers

These extra markers appear only in the full-map view:

- A small diamond marks concealed control. The outline shows the actual controller; its center shows the allegiance being advertised.
- A thin ring shows capture progress.
- A dashed attack link marks a concealed capture attempt.

Private views show only that player's received knowledge, operations, and report markers. The full-map view does not change what either bot knows.
