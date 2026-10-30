# Durable single-task recovery — 30 October 2026

T015 is implemented and verified offline: **32 new recovery checks and 542 Python tests pass**.
An explicit internal resume reuses verified durable decisions/results, preserves the original root,
and blocks unmatched reserved or settled operations before dispatch. No actual provider request,
model generation, qualification refresh or source acquisition occurred. The earlier HTTP 500 remains
undetermined and its uncertain usage remains charged. Public single-mode controls remain T017.

## Selected persistence boundary

The installed review covers LangChain 1.4.7, LangGraph 1.2.18 and langgraph-checkpoint 4.3.1.
`BaseCheckpointSaver` stores generic channel values and pending writes; the installed
`JsonPlusSerializer` defaults to permissive object reconstruction unless restricted. This feature
instead uses strict host-owned public checkpoints and typed message reconstruction into the existing
`create_agent` runtime. It does not persist opaque graph, exception, callback or runnable objects.
The [plan](../../../specs/002-investigate-research/plan.md) and
[contract](../../../specs/002-investigate-research/contracts/interfaces.md) record this selection.

`single-checkpoint-v1` binds task/owner and the immutable root: request/context, configuration,
limits, original creation/deadline, code/lock, checkpoint schema, installed runtime, counter profile,
copy policy, corpus and the exact complete reservation records. It retains only bounded public call
observations, validated normalized SDK decisions, typed tool results, evidence packets and usage.
SDK correlation IDs are saved explicitly because the provider may omit IDs that the SDK generates.
Private model channels and arbitrary additional record fields are rejected.

An accepted SDK marker alone is not authority: its matching model reservation must be settled,
successful, non-overrun and carry the observed model identity. Inventing an accepted decision in an
otherwise empty checkpoint is rejected before tools or inference. Mixed finish/research decisions
also cannot enter reconstructed continuation history.

Snapshots are saved initially, after an accepted model decision, after each verified tool result,
and at terminal completion. Bodies are immutable, hash-checked CAS objects capped at 8 MiB. The
existing `Store.save_checkpoint` transaction publishes their pointer and step event atomically.
An orphan CAS file is not a checkpoint or permission to replay. Existing reservation rows are
durable dispatch intents; missing verified output remains a fence even when usage is settled.

The existing schema `0002_reservations` already provides the required pointer, ownership and ledger
transactions. **No migration or new dependency was needed**, and the original database was not
migrated. Imports, constructors and doctor retain their passive behavior. Checkpoints are scoped to
the original task; no long-term preferences, feedback store or custom worker graph was added.

## Explicit recovery behavior

`InvestigationRunner.resume(task_id, owner_id)` is an internal library method. Under the same
exclusive task lock it verifies root/code/config/schema/runtime/profile/policy/corpus identities,
CAS hashes, the exact reservation snapshot and original source bytes. Nonterminal continuation
requires the original active deadline and compatible existing qualification. It never creates a new
root, resets time, releases uncertainty, repairs a model response or retries an operation.

Typed `HumanMessage`, `AIMessage` and `ToolMessage` values are rebuilt from verified public records.
Already saved tool results are reused without execution or charge. Any remaining model-selected
tools run through the same guarded middleware, typed wrappers and host service, with fresh permits
only for genuinely unexecuted operations. If a new reservation exists without matching durable
output, recovery refuses the whole continuation instead of guessing which operation to resend.

A completed durable finish can publish without another model/tool call, subject to source checks,
cancellation and original-deadline fallback. Terminal stopped results retain their honest partial
outcome and original usage. Existing observations from T014/T025 cannot be promoted to checkpoints.
Even an empty saved checkpoint requires explicit compatible resume rather than fresh execution.

New single portable bundles include the checkpoint object. Passive verification binds its terminal
result, root, schema, corpus, code/lock and reservation snapshot to the trace/report. Historical
bundles without checkpoints retain their existing path. These checks establish consistency, not
semantic support or authenticity independent of the original journal and source assets.

## Agent-run verification

- **32 new checks pass.** They cover restart after a decision, tool and finish; empty checkpoint
  recovery; missing/unmatched model output; all root/code/lock/schema/runtime/profile/policy/corpus
  identity fences; ownership/lock/deadline/configuration/cancellation/source/CAS/private-channel
  rejection; unrecorded reserved and settled tool attempts; forged accepted decisions without a
  model dispatch; passive construction; and a rehashed
  portable checkpoint with a false reservation snapshot.
- **Five hard process-exit drills** use the installed framework over controlled HTTP: death during
  dispatch; after response settlement but before output persistence; after a durable finish; after
  the first tool in a group; and after writing a CAS object but before committing its pointer.
  Reserved calls remain unresolved; settled calls without output remain spent. A saved finish
  publishes with no resend. A saved first-tool result is reused while only the remaining tool and
  next model call execute. All original root limits and timestamps survive.
- Full suite: **542 passed, one actual-model test deselected**. Ruff lint/format, strict mypy
  (46 modules), JavaScript syntax and three existing UI fixture checks pass. Tests first failed
  before implementation. A test-module name collision was corrected with a recovery package
  namespace; default collection still includes all original tests.
- Rebuilt wheel/source identities match. Installed passive doctor/help/assets/empty UI and explicit
  temporary migration checks pass. Network/process-denied imports, state construction and missing
  qualification denial pass. The installed wheel passively verifies a newly recovered fixture
  bundle with six objects, two model calls and one tool charge. It also reads the historical failed
  actual bundle with its uncertain reservation and blocked readiness unchanged.
- All **440 pinned prior files and active qualification pointers** remain unchanged. All 15
  historical fixed bundles and 127 review-packet hashes verify. Original 5/10, 9/10 and 10/10 native
  results remain intact. Lock remains
  `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.

Machine evidence is in [recovery.json](recovery.json). Real OS process exits are engineering evidence
over fixture HTTP, not actual-model or research-quality evidence. Source/model/tokenizer assets,
protected evaluations and old reports were untouched. No GitHub workflow, browser/container rebuild,
remote CI, push or release occurred; no human learning fields were authored.

T016's additional in-flight cancellation, late-output, race and retry/repair drills are next.
T017 public controls, the actual provider/agent gate, source/scientific review, human learning and
release readiness remain open. Nothing in this checkpoint authorizes another actual generation.
