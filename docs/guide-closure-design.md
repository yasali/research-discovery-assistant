# Guide interface and qualification closure

9 November 2026. The user's whole-guide completion instruction covers additive interface closure.
The four feature implementations are present through Remember/Improve T007. This design addresses
remaining guide §15 entry points and the final-source qualification ordering; it grants no model,
source, human, held-out, comparison or release acceptance.

## First bounded contract: guide CLI parity

Investigate T115 adds `research-discovery-assistant mcp --corpus ID` using the existing locked
MCP2.3.0 server and frozen ResearchTools. It explicitly creates one owned internal Fixed-shaped
root with max_model_calls=0, original12-tool/120-second limits and an exclusive execution lock.
Only registered frozen corpus data is accessible; no model, acquisition, migration, HTTP listener,
client-selected owner or hidden retry. Start metadata goes to stderr, protocol bytes only to stdout.
Close/timeout/cancel preserves journal/accounting and terminates its own root, not another holder.
Imports/help remain passive. Existing private_mcp behavior remains unchanged. A real separate-process
SDK client must initialize, discover, call and close through the public entry point.

Guide `run --mode coordinated --task TASK_ID` is an additive CLI alias: coordinated maps to the
existing Coordinate envelope, and --task executes only an existing owned queued original root.
It never replaces a request, limits, deadline or spent usage. Reject mixed old-task/new-question/
filter/paper/worker arguments and evaluator-bound roots. Existing --query/--corpus commands and
native API/serialized schemas remain intact. New query-based Coordinate dispatch uses its same
readiness gate; no unavailable mode becomes available. No held-out/task-label registry is read.

Tests precede code: parser/passivity, closed gates, owner/mode/argument rejection, unchanged
original root/accounting, and real MCP protocol versus direct payload/charge boundaries.

## Qualification ordering correction

Coordinate T009 currently places implementation of coordinate_readiness.py after T008 actual
probes. That would change package_hash and invalidate the very evidence publication needs.
Prepare the verifier, closed-by-default runtime gate and data-only publisher prospectively, before
final source/wheel freeze. Current Single and exact one-/two-worker declarations/operators follow
that freeze. Publication remains conditional on genuine current evidence and changes data only.
No actual inference is part of the software preparation. Preserve all prior outcomes and main
preview. Contracts and source/installed readers must reject fixture/reshaped flags, wrong roots,
unknown/late usage, source drift and stale scope before any gate opens. Final actual probes remain
once-only, first unsuccessful dependent case stops, with unstarted outcomes recorded.

The actual/human/held-out/fair-comparison/learning gates remain distinct. Guide examples do not
permit inspecting protected labels, upgrading dependencies, creating workflows or publishing.
