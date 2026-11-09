# Coordinate learning record

This record separates agent-run engineering from human learning. The user assigned implementation;
no human prediction, execution, explanation or mastery response has been supplied for this exercise.

![Shared Coordinate architecture, including original-root ownership and the verified-packet bypass](../diagrams/coordinate_architecture.svg)

| Required human checkpoint | Current evidence |
| --- | --- |
| Sketch graph before fan-out | Agent-generated diagram exists; human sketch/prediction pending |
| Predict success/missing-evidence/failure routing | Human answer not supplied |
| Predict ownership of state, permissions and counters | Human answer not supplied |
| Run one worker, then two under the same total budget | Agent controlled runs recorded; human execution pending |
| Predict/execute/explain the last-allowance race | Agent software race passed; human prediction/explanation pending |
| Interrupt/restart and explain retained state/replay | Agent recovery tests passed; human exercise pending |
| Explain LangChain loop versus custom LangGraph parent | Implementation distinction below; human explanation pending |
| Identify coordination overhead after execution | Agent observation below; human answer pending |

The parent owns routing, assignments, the execution lease and final publication. SQLite owns the
original task, reservations and checkpoint pointer. Each worker owns only its private public
history, namespaced operations and snapshots. The host owns tool admission, source membership,
original deadlines and cancellation. A model proposes typed actions; source text cannot grant
permissions, change ownership or create tools/providers.

LangChain supplies each bounded create_agent loop and SDK projection. LangGraph supplies the
explicit plan→Send workers→aggregate→validate→publish parent. A committed slot visibly bypasses
worker execution on recovery, but still passes source/history/journal validation. No new root,
deadline, coordinator model call or recursive delegation is introduced.

Agent-run controlled drills cover empty/successful siblings, invented/unread passage references,
shared source dedup, loops, fan-out/process cancellation, local tool timeout, crashes after worker
commit and before publication, and actual delivered source injection asking for an unknown tool.
The host rejects that tool; this tests authority, not a claim that an actual model resisted injection.
The concurrent input-reservation drill admits exactly one15000-token reservation against the
original20000 pool and retains its unresolved charge. Recovery tests repeat zero completed calls.
Details and original logs are linked from [software drill evidence](../evidence/coordinate/graph.md).

A concrete coordination cost is extra private snapshot/source validation and serialized root CAS
updates. The shared model-turn lock also limits generation concurrency on the single local backend.
No controlled test or parallel graph establishes a latency/coverage benefit; compare actual
resource use and original-root completion under the [fair-comparison handoff](../coordinate-comparison.md).
Scientific/source judgement, actual-model qualification, held-out evaluation and human learning
remain separate. The delegated paragraph-level Methods judgement is an agent review, not a human
learning response or acceptance of an entire task set.
