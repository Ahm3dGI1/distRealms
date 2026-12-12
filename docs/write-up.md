# DistRealms: trust is lethal

You were born a commoner. You fought your way up the ranks, and now you are finally ruling a kingdom. On your first day, a governor tells you the border is safe, but your advisers say resources are going missing. Some reports arrive late. Others disagree.

These are the same people you knew before. The faces and official seals are familiar, but you cannot tell who is still on your side. Someone might be lying, or simply repeating old information. You still have a kingdom to run.

This is DistRealms. Part of the inspiration came from the [Byzantine generals problem](https://www.microsoft.com/en-us/research/publication/byzantine-generals-problem/): how can a group reach a common decision when some members might be lying?

DistRealms is a real-time strategy game built with Python and Pygame. You start with a capital, expand your kingdom, and depend on reports to understand what is happening beyond it.

## Your kingdom only knows what reaches it

A distributed system is a group of computers working together by exchanging messages. In DistRealms, each node represents one of those computers, and your capital collects the information they send back.

Capturing nearby nodes gives you more compute to spend on expansion, fortification, or investigating something suspicious. Capturing the other player's capital wins the game.

The terrain is visible, but information about who controls a node comes through reports. Your nodes tell the capital about themselves and their neighbors. Areas outside that reported coverage are darkened, and information you learned earlier can become outdated.

For the example in this post, you rule the Red kingdom of Minerva. Blue is the other kingdom. Your border node B connects to node A, which reaches the capital through another relay.

I prepared this encounter inside the game to follow it from capture to recovery. It uses normal costs, income, and timings, with message loss switched off to make it repeatable. All screenshots show Red's view, and the times are simulated game time.

## Your border report describes the past

Nodes send reports every two seconds. B's message passes through A and the relay before reaching your capital. Each connection takes two seconds, so the report takes six seconds to arrive after it is generated.

![Red's border node B sends a report through A and another relay to the capital. Three connections at two seconds each mean six seconds of travel.](images/report-path.svg)

Even a report that just arrived describes the past. You could receive an update every two seconds while each one shows the frontier six seconds ago. Blue may already have moved further.

In a normal match, messages can also get lost. The default chance is 10% for each transmission. Reports traveling along the same connection can be forwarded together, so one lost transmission can leave several nodes without an update. Another part of your kingdom might still be reporting normally.

Reports also act as **heartbeats**, showing that a source has been heard from recently. Each reported owned node has a marker for its last report's arrival. After enough time without one, it becomes overdue.

That creates your first decision: investigate, or wait for another report? A timeout tells you that information is missing. It cannot tell you whether a message was lost, a route broke, or a node was taken. And receiving reports on time does not mean the source is honest.

## B still looks loyal

While you rely on reports from the border, Blue reaches B and chooses a concealed capture. In this encounter, the attack starts at 10 seconds and finishes at 14 seconds.

Blue now controls B and takes half of its compute production. Your total income falls from 2.75 to 2.625 compute per second, but B continues telling your capital that it belongs to Red.

![At 20 seconds, Red's view calls B Reported as yours and shows a recent report, even though Blue controls it. Red's income is 2.625 compute per second.](images/encounter-concealed.png)

*At 20 seconds, B is the selected node at (0, 0). Its report arrived just now, and the card still says “Reported as yours.” Blue already controls it.*

B created that report at 14 seconds, after the takeover. It is actively maintaining the lie.

This is **Byzantine behavior**: a faulty participant can keep working while sending misleading information. You cannot discover this takeover just by checking whether B is still talking.

Each node uses a [digital signature](https://csrc.nist.gov/glossary/term/digital_signature) on its reports. It creates this with a private key, a secret used to sign messages. Your capital checks the signature with a matching public key. This provides **authentication**, identifying which key signed the report, and **message integrity**, detecting changes made after it was signed.

But B keeps its keys when captured. Its seal still checks out, even though it is now working for Blue. Authentication helps establish where a message came from; it does not establish that the message is true.

![Blue controls B and takes half of its compute, while B keeps reporting its former allegiance to Red. A paid cross-check from A can challenge that claim.](images/concealed-node.svg)

Blue also gains a foothold for further captures. Another option, Hide expansion, makes B report adjacent Blue-controlled nodes as neutral. Here, Blue only maintains B's old allegiance.

## Ask someone besides B

Your income has fallen, but B still looks friendly. You can spend 10 compute on a **Cross-check**, asking neighboring node A to inspect B.

A's answer travels through the relay to your capital, avoiding B. The suspect does not have to carry the evidence against itself. In this encounter, you ask at 20 seconds and the reply reaches you four seconds later.

![At 24 seconds, B is still reported as Red's node, but A's cross-check names Player 2 and the Reclaim button is available.](images/encounter-evidence.png)

*At 24 seconds, the card still says “Reported as yours,” but A's inspection names Player 2, Blue. The line “via -1, 0” identifies A as the witness. Reclaim is now available.*

This uses **source diversity**, asking a different observer, and a small form of **path diversity**, sending its answer around B. One challenges B's claim; the other avoids relying on B to deliver that challenge. Real networks also [compare information from different peers](https://www.rfc-editor.org/rfc/rfc7416.html#section-7.2.5) to investigate compromised participants.

A's evidence stays separate from B's friendly claim, with its source and age visible. Ordinary neighbor reports can repeat B's advertised allegiance; Cross-check is the specific action for investigating it.

You still have to judge the evidence. A might be compromised, or its reply delayed or lost. Two routes carrying A's answer give you one witness. A's route avoids B, but it could share other relays with B's usual route.

Here, A is honest. In a match, you have to decide whether its evidence is worth acting on.

## Taking B back and hearing that it worked

You start the reclaim at 24 seconds, paying the normal 40 compute. Four seconds later, at 28 seconds, B is back under your control.

Your capital has not received confirmation yet. The capture's task slot stays reserved until its completion report arrives. The action and your knowledge of its result happen at different times.

The reply is an **acknowledgement**: it tells the requester what happened. In this encounter it arrives at 34 seconds, six seconds after the reclaim finished. The old conflicting evidence clears, and the task slot becomes available again.

![At 34 seconds, the selected node card shows Capture confirmed, the task slot is free again, and Red's income is back to 2.75 compute per second.](images/encounter-reclaimed.png)

*At 34 seconds, the reclaim is confirmed. B's ordinary map claim looked friendly throughout the encounter; the evidence and completion report explain what changed.*

Here is the same encounter from both sides of that information gap:

| Game time | Actual controller of B | Information available to Red |
| --- | --- | --- |
| 10s, attack starts | Red | B is reported as friendly. |
| 20s, after concealed capture | Blue | B keeps reporting Red; income has fallen. |
| 24s, after Cross-check | Blue | B still looks friendly, but A's inspection names Blue. |
| 28s, after reclaim executes | Red | The reclaim confirmation is still traveling. |
| 34s, after confirmation | Red | The success reply has arrived and the task slot is released. |

In a normal match, a completion reply can also be lost. That does not undo the action; it leaves you uncertain about the result. The same problem appears in [real systems when requests time out](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

You can use **Check status** to ask the original launch node for the stored result. It does not launch another capture. If both replies arrive, the game recognizes that they refer to the same action and confirms it only once.

Recovery still depends on communication. Its reply can be lost too, and an unreachable result source can leave a task slot occupied in the current MVP.

*The screenshots use [World Map Hex Tiles](https://2minutetabletop.com/product/world-map-hex-tiles/) by Ross McConnell / 2-Minute Tabletop under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The game adds borders, labels, and lighting effects.*

## What if B stopped passing information on?

A compromised node can cause damage without changing a report's contents. Failing to send or forward an expected message is an **omission fault**. B could do this deliberately, passing along routine updates while dropping warnings about Blue. This is a [**selective-forwarding attack**](https://www.rfc-editor.org/rfc/rfc7416.html#section-7.3.3): some communication still works, making the interference harder to notice.

B could also [deliberately delay a genuine report](https://www.rfc-editor.org/rfc/rfc4593.html#section-4.6). Its signature would still be valid, but the warning might arrive after Blue had already moved further. These attacks affect **availability**, whether needed information can be obtained, and **freshness**, how current that information is. A signature cannot force a node to deliver promptly.

**Fault tolerance** means continuing useful work despite failed or misbehaving components. Asking A through a route around B follows part of that idea by reducing dependence on one node. It still needs an honest witness and a route that can deliver the answer.

The MVP implements false local claims, along with simulated network delay and loss. Players cannot yet tell B to delay or selectively drop forwarded reports. Those would extend the security mechanics later.

## Why I kept it as an MVP

My original proposal included more protocols and failure types. I concentrated this version on the decisions we just followed: expand, depend on reports, compromise a node, investigate, and recover.

The node network is simulated inside one game, rather than across separate computers. This let me control delay, loss, and deception while working on their effects on play. Player orders have no outward travel delay, and compute is credited without traveling through the report network.

The game supports playing against a bot, two human player windows on one computer, and watching bots play. Bots receive only their own reports, so they must also explore to find the other player. More playtesting is needed to see whether the uncertainty is interesting, investigations are understandable, and matches stay fun.

## What I would add next

I would first improve the existing loop, then add mechanics that introduce a clear choice:

- **Ask a different witness.** Cross-check currently chooses a witness automatically. Choosing another source and comparing disagreements would help when you suspect A is also compromised.
- **Control what a captured relay forwards.** Delaying or dropping selected reports could make an alternate route worth protecting.
- **Keep another copy of a result.** This is replication: storing information in more than one place. A second node could help recover a result when the original source becomes unreachable. That copy should cost resources, making reliability something you invest in.
- **Temporary failures and separated networks.** A node could stop and restart, or part of your kingdom could lose contact with the capital. This would introduce crashes and network partitions, where parts of a system cannot communicate.

Voting between witnesses or choosing a replacement capital could come later. Those would change the game more substantially, so I would first improve the current mechanics.

## Where this leaves the game

B looked friendly before the attack, during the takeover, and after you reclaimed it. What changed was who controlled it and what evidence reached you.

That is the part of distributed systems I wanted to turn into a game: depending on messages while understanding what they can establish. I would like someone to finish a match understanding why they trusted the wrong node, or how checking another source helped them win.

DistRealms is still an early version of that idea. The next step is to find out which of these decisions people enjoy making and build from there.

The game and setup instructions are in the [project repository](https://github.com/Ahm3dGI1/distRealms).

## Further reading

- [The Byzantine Generals Problem — Lamport, Shostak, and Pease](https://www.microsoft.com/en-us/research/publication/byzantine-generals-problem/), the agreement problem behind the game's malicious nodes. DistRealms does not implement Byzantine agreement.
- [Digital signature — NIST](https://csrc.nist.gov/glossary/term/digital_signature), on how signatures establish origin and integrity.
- [Routing security threats and defenses — RFC 7416](https://www.rfc-editor.org/rfc/rfc7416.html#section-7.2.5), a more technical look at compromised nodes, comparing sources, and selective forwarding in low-power networks.
- [Interference with routing exchanges — RFC 4593](https://www.rfc-editor.org/rfc/rfc4593.html#section-4.6), including withheld messages and delayed responses.
- [Timeouts, retries, and backoff with jitter — Amazon Builders' Library](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/), on why a missing reply does not prove an action failed.
