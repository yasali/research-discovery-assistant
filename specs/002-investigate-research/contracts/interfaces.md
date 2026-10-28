# Investigate interface contracts

The first two-message integration and explicit smoke CLI are implemented through T001–T005.
Shared tools and typed framework wrappers are implemented through T006–T007; MCP and adaptive runtime
remain planned until their separate task evidence passes.
Fixed CLI/API/UI and historical artifacts remain supported. Imports, doctor and read endpoints do not provision or invoke inference.

## First model integration

`LangChainModelAdapter.generate(packet, ledger, task_id, owner_id)` follows the existing fixed adapter
contract and returns its validated public `ModelCallResult`. The host supplies all authority. It
accepts current two-message v3 packets only; tools/history/streaming are not first-phase inputs.

Before any provider traffic, retain existing packet/count/qualification/root checks and reserve one
model operation. Identity inspection and the chat share that attempt/deadline. At actual chat forward,
recheck task active/time. SDK synchronous IO is denied. Exactly one validated async chat is forwarded;
a duplicate send/implicit retry is denied. No constructor validation or hidden metadata request is
allowed through the SDK transport.

Validate method, exact loopback destination/path, no query, complete decoded messages/model/schema/
options and stream/reasoning flags before forward. Permit only installed-source-verified empty-field
or numeric serialization differences; record them and forward the original host packet bytes.
Never forward SDK authorization/cookies/arbitrary headers. Disable tracing/cache/callbacks, including
ambient tracing and inherited runnable context, so another egress path cannot bypass admission.

Inspect bounded raw provider response and counters before SDK normalization. Unexpected thinking/tool
channels are not given to the SDK. Retain known raw counters even if SDK normalization fails; unknown
usage stays reserved. SDK public content/usage must agree with the raw response. Reconciliation occurs
in finally after failure/cancellation too. Public errors are stable bounded codes, without secrets.

Available CLI: `integration-smoke --backend langchain` performs two protocol-only calls through direct
and framework adapters using the same public packet/root. Original ceilings remain authoritative;
actual execution is explicit, never an import/doctor side effect. The command reports every outcome,
version/identity, safe serialization differences, timing and known/unknown usage. It does not change
fixed qualification or qualify tools, an agent loop or research quality.

## Shared tools implemented; real MCP is the next task

The common execution service owns admission and validates returned evidence. Framework/MCP wrappers
share these contracts without policy copies:

| Tool | Model-visible arguments | Limits / normal outcomes |
| --- | --- | --- |
| search_papers | query, approved filters, limit | <=10 papers; deterministic frozen search |
| get_paper | registered paper ID | metadata/version/access or unavailable |
| search_passages | 1–5 registered paper IDs, query, limit | <=20 exact passages |
| read_passage | registered passage ID | verified bounded text/locator/hash |
| fetch_permitted_text | registered paper ID | frozen mode returns stored/unavailable; no acquisition |

Root/owner/corpus/mode/operation ID are trusted runtime bindings. Reject unknown fields, arbitrary
URLs, wrong-corpus IDs and tool names before dispatch. A model proposing multiple tools does not
combine them into one allowance. Frozen unavailability cannot expand permissions.

T006 execution detail: the passive constructor accepts an immutable host `ToolContext` and optional
matching host ledger. Calls accept JSON objects only (64 KiB maximum); all unknown fields are
forbidden, integer limits are strict, and JSON filter arrays retain the existing filter contract.
The five argument schemas contain no authority or URLs. A query is literal search data, never a
fetch address. Validate the owned active task, bound corpus and registered IDs before reserving.
A read-only `Store.has_registered_passage` lookup establishes presence only; integrity/source
verification still follows admission. An optional trusted reader factory in `Retriever` permits
the service to check cancellation/deadline before each source read, without changing default
retrieval behavior or creating storage. These two narrow supporting edits are part of T006.

Each actual service execution reserves exactly one tool attempt and settles it in `finally`,
including empty/unavailable/failed/timed-out/cancelled attempts. No automatic retry. Every explicit
retry needs a new host operation ID and existing ledger eligibility. A reused operation cannot
dispatch again. Source IO runs off the event loop with a root-bounded timeout; cancellation withholds
late results and stops subsequent source reads. An already-started local read may finish.

Return the existing strict `ToolResult` envelope with one tool-specific payload, at most 256 KiB.
Passage results retain exact text/hash/locator/source/version and exact returned passage provenance.
Paper metadata and stored-text access references are not passage-reading evidence. Frozen fetch
verifies registered stored full-text bytes and returns access references, or typed unavailable;
it neither downloads nor claims that the complete paper was supplied to the model. Stable bounded
error codes exclude diagnostics. Wrapper parity compares the same JSON result with only host
`operation_id` and measured `duration_seconds` removed via one shared normalization helper.

MCP uses a private host-started stdio server with real initialization, discovery and calls. Bind
server authority at trusted startup; protocol IDs/headers are not ownership. Bound initialization/
discovery, publish output schemas, disable unsupported continuation/claim/sampling/elicitation paths
and independently admit each server execution. Compare direct/framework/real-client payloads and
errors. MCP installation/transport details require their own actual pinned-source review.

## Later runtime and user controls

Only after separate history/tool counter qualification and all ten public native-tool probes may
`create_agent` execute `single` mode. Add tested `single-v1` recovery/ledger/provenance allowlists.
`run --mode single`, UI selection and existing status/cancel/resume/trace/export routes then retain
safe outcomes, original limits/deadline and per-producing-call evidence membership. Do not advertise
those commands as available before their tasks pass. Keep custom Coordinate graphs/preferences out.

Human learning/semantic decisions remain separate inputs. Independent reviews never rewrite old
reports; held-out paths are neither discovered nor read by these contracts.
