# Coordinate T005 actual parent graph

The installed LangGraph StateGraph uses plan → Send workers → aggregate → validate → publish.
Workers run the installed LangChain create_agent loop under one original root, execution lease,
ledger and deadline. The parent introduces no model call. All nodes have retry max_attempts1;
framework checkpointer, cache and store are disabled. Only typed source-verified immutable worker
packet identities are reduced. Runtime host authority is separate from public graph state.

Completed workers, including terminal snapshots awaiting packet commit, are verified before reuse.
Explicit recovery after aggregate/publication-stage crashes repeats zero completed model/tool IO.
A replacement packet is rejected. Root cancellation, framework NodeCancelledError and process
cancellation prevent publication; reported/unknown charges stay recorded. Publication revalidates
sources and original authority and checks the original deadline before and after writing.

All180 affected tests pass in the final combined regression batch. An additional explicit invented
passage-ID case is recorded separately. Existing Single execution/recovery/evidence and all eight
legacy schema fingerprints remain compatible. Ruff, formatting and mypy pass. These are controlled
software results, not actual model quality or semantic/source/human acceptance.

## Guide drill evidence

| Drill | Controlled result |
| --- | --- |
| Empty worker alongside success | Partial coverage, valid sibling retained |
| Unread/fabricated support | Unsupported worker conclusions excluded |
| Same source/paper version | One citation/claim, all origins and overlap recorded |
| Loop | Worker action share and global root ceilings stop further admission |
| Fan-out cancellation | Only original started call charged; no late publication |
| Parent crash | Completed packets reused with zero extra worker IO |
| Source asks for new tools/provider | Actual injected frozen paragraph delivered; typed host rejects delegate |

One-, two- and three-worker parent runs publish within one root. Concurrent15000-input reservations
against the original20000 pool admit exactly one and retain its unresolved reservation. A local
tool timeout leaves the safe sibling usable. Process interruption keeps unknown model usage.

Concurrent source reads initially exposed an intermittent SQLite lock failure. A source callback
held a read transaction while opening a second root connection, as a sibling writer waited to
commit. Worker source threads now check the original deadline and stop event without nested root
connections during that bounded read window. Original root authority is checked outside the window
before admission/reservation and after the thread returns; late output still fails the host checks.
Repeated overlap cases and a deterministic no-nested-connection invariant pass after the fix.
Original development failures and diagnostics remain in the hashed log inventory.

The working main app/proof, source/model assets and historical outcomes are unchanged. Human graph
prediction/execution/explanation, fair scientific comparison, held-out evaluation and release gates
remain separate and open. [Checks and hashes](graph.json).
