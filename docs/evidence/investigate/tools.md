# Shared frozen tools and LangChain wrappers — 28 October 2026

Investigate T006–T007 are implemented. `ResearchTools` owns the five bounded research operations;
`build_langchain_tools` exposes typed real `BaseTool` objects backed by that service. These are
internal components, not an available adaptive-agent mode or a completed MCP implementation.
Discover remains the default. No dependency, source/model asset or scientific acceptance changed.

## Service boundary

The passive constructor binds immutable host task/owner/corpus/frozen context. Public JSON argument
schemas contain no ownership, permission, operation ID or arbitrary fetch address. Unknown fields,
coerced limits, malformed/oversized input, unknown tools and wrong-corpus IDs fail before source IO
and reservation. Task access, deadline and immutable corpus identity remain host checks.

Each actual execution reserves one existing root tool allowance before source/index execution.
Empty, unavailable, failure, timeout and cancellation consume that attempt. Final reconciliation
settles tool usage even after cancellation. No implicit retry or reusable permit exists; an explicit
eligible retry uses a new host operation ID and another allowance. A four-caller last-unit test
admits one execution. The fixed-only workflow allowlist is retained until T011.

Search returns at most ten papers or twenty passages from one to five selected papers. The service
revalidates strict tool-specific payloads, registered records, source membership and exact returned
passage identities/text/hashes/locators. Results over 256 KiB are withheld. Source errors expose
bounded stable codes. Missing local bytes return unavailable; frozen fetch never acquires text.
Stored full-text access returns verified source references with `stored_access_only`, not a claim
that a complete paper was read or supplied. Passage provenance contains only returned passage IDs.

The supporting Store lookup checks passage presence only, scoped to the bound corpus. It is not
evidence verification. Retriever's optional trusted reader factory preserves its default behavior
and lets the service check cancellation/deadline before each source read. IO runs off the event
loop within the smaller of the original tool timeout and remaining root time. Late output is
discarded, and a stopped invocation cannot start another source read; an already-started local read
may finish. No data directory or migration is created by construction.

## Framework boundary

Installed `langchain-core==1.7.0` `tools/base.py` was inspected: its normal async path starts callback
handling before validation, may transform validation errors, and formats correlated results into
`ToolMessage`. Source SHA-256:
`a2f7b4f18aaa3f6db1399f224f6303691cb46ac3b9ba36bf1aa87704a504edd1`.

The wrappers publish the common argument classes through normal framework schema conversion, then
delegate async execution and all research policy to the service. They bypass BaseTool's alternate
validation/callback path, explicitly disable tracing, and isolate inherited runnable context.
Synchronous entry points are denied before callbacks. Runtime config/callbacks and model correlation
IDs cannot change authority, reserve resources or select an operation ID. Host operations use fresh
UUIDs. A mismatched tool-call name cannot select another registered tool through the wrapper.

One common `normalized_result` helper removes only operation ID and measured duration. Direct and
framework results otherwise agree exactly, including empty/unavailable/invalid outcomes and exact
passage payloads. Correlated tool messages contain that same JSON with a bounded correlation ID.
There is no wrapper reservation, repair or retry. Tests include a synthetic tracing-key/callback
canary; credentials and research data never reach a callback in these checks.

## Agent-run verification

Tests were written and observed failing before each new module existed. A later missing-local-byte
case also failed before correcting its unavailable classification. The final results are:

- **50 focused checks pass**: 37 service checks and 13 real-framework wrapper checks, all using
  explicitly synthetic temporary source fixtures. The four existing retrieval regressions also pass.
- **302 Python tests pass**, one actual-model test deselected. Ruff lint/format, strict mypy
  (37 source modules), JavaScript syntax, three isolated UI checks and `git diff --check` pass.
- An earlier full run failed because a formatter changed package bytes while pytest was running;
  the existing code-change guard rejected those roots. After source edits stopped, the full suite
  passed. The guard and expectations were unchanged.
- A rebuilt installed wheel passes packaged lock/profile, passive doctor/empty UI and explicit
  temporary migration checks. New installed shared-tool/framework construction and schema conversion
  also pass with network connection and subprocess creation denied. The existing isolated locked
  dependency environment was reused, replacing only this project's wheel; this was not a new
  dependency resolution or container rebuild.
- All **15 historical bundles** and **127 review-packet file hashes** still verify. The old summary
  SHA-256 remains `8265b7a1ee426175a49c704cca238a8a01ec35074486c0183ac809da45ab7cd9`.
  The runtime lock is unchanged:
  `719eaa318c4bbef82ca442cf0e0a08f39ac24476f5e9b5cea660a5af2a946751`.

These are agent-run software checks. No new inference, live source request, native-tool capability
probe, semantic review or human learning result was performed. Browser/container/remote CI checks
were not rerun; no UI changed. Historical review outcomes and all open gates remain intact.
Next dependency: T008, separately reviewed MCP installation and actual private stdio parity.
