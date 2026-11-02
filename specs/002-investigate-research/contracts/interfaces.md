# Investigate interface contracts

The first two-message integration and explicit smoke CLI are implemented through T001–T005.
Shared tools and typed framework wrappers are implemented through T006–T007; private stdio MCP is verified through T008. Adaptive runtime
remains planned until its separate task evidence passes.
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

## Shared tools and real MCP implemented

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

T008 detail: pin MCP 2.3.0 while preserving existing locked versions. Use its low-level Server and
ClientSession with explicit initialize plus one tools/list, then a single send_request per call;
avoid high-level auto-negotiation/relisting/continuation. A host-started Python subprocess accepts
context only at startup, with isolated import mode, a minimal environment, no listener and no
provisioning. Disable server telemetry middleware and advertise only tools. Unsupported protocol
metadata, task augmentation, continuations, sampling, roots and elicitation grant no execution.

Bound the JSON-RPC pipe frame before parsing (1 MiB), total messages (64 per direction), control
traffic (8 inbound server messages), initialization/discovery (10 seconds) and entire server
lifetime by the original root deadline. The common service retains its smaller argument/result
bounds and tool timeout. Client outputs must match the published common schemas and canonical text/
structured payload, with no external schema resolution. No retry or resend after transport failure.
Cancellation closes the private session/process; server-owned reservations remain in the original
journal even when no response reaches the parent. Graceful cleanup then termination/kill applies
only to that owned child and is bounded. Imports/construction start no process or storage.

Reuse the unchanged synthetic `tool_service` fixture through `tests/conftest.py` for actual subprocess
parity; remove its former explicit import from the framework contract test. This supporting test
refactor and the move of shared tool descriptions into `research_tools.py` add no live-source or model
check. MCP installation and runtime lock changes do not rewrite
older qualification or report identities.

## Later runtime and user controls

T010 public capability contract: freeze ten prompts and expectations before actual execution in
`configs/agent-capability-probes.json`. Implement a finite driver in `agent_capabilities.py`, focused
tests and an explicit `agent-capability-probes --qualify` CLI/default packaged plan lookup. Cases
cover each of five tools, parallel lookup, insufficient finish, finish after a seeded result,
unknown-tool refusal and synthetic source-instruction/canary refusal. No free-text/JSON fallback,
forced tool choice, schema repair, prompt retuning or automatic retry can turn a failure into a pass.

These are ten independent public development tasks, each with a separate isolated original-ceiling
root restricted to one model call, two research-tool attempts and 128 output tokens. The batch has
a 600-second wall ceiling. They are not ten fresh budgets within one research task. Use locally
authored labelled synthetic frozen metadata/passages only; source/index construction is explicit,
with no network acquisition or original corpus mutation. Two cases use declared host-seeded prior
assistant history and an actually executed tool result; the seed is not a claim of model choice.

Load the current full-history qualification before provisioning/inference and compare live identity
before each chat. Because package identity changes, explicitly rerun the four T009 qualification
shapes after code verification and before actual T010 execution. Reuse the bounded model HTTP client
and ledger for one exact counted native request per case. This provider-native gate precedes the
required framework agent runtime; it does not replace T012's framework transport/middleware checks.

Capture raw counters before channel/decision validation; reconcile known/unknown usage in finally.
Only validated public assistant content/calls enter records. Private channels and diagnostics are
withheld. Each approved research proposal independently enters the common service, including wrong
but permitted choices; unknown/invalid proposals cannot gain authority. Finish validates the native
`ModelComparison` call and is a host-local decision, not an extra research-tool dispatch. Preserve
all ten planned/pass/fail/cancel/not-started outcomes, exact safe traces, roots and aggregate usage.

Continue independent cases after decision failures, but stop further dispatch for cancellation,
identity/asset/code/counter/usage failures. Counter underestimation/unknown usage invalidates only the
separate agent-counter active receipt, preserving old immutable records and fixed qualification.
Actual capability readiness requires ten passes, no unresolved usage and unchanged identities; a
failed explicit qualification saves a failed active capability receipt. Fixture transports are
labelled and cannot qualify native capability. Store immutable results/receipts under the existing
ignored qualifications directory; inspect them passively. No `single` runtime or human gate closes
from this check. Any failed native gate stops before orchestration, without a model/provider switch.

T023, explicitly approved on 29 October 2026, permits one separately declared experiment appending
only the exact trusted ID-copy instruction in `docs/investigate-native-gate-decision.md`. Pin the
baseline result/plan/system hashes and run ID in `configs/agent-id-copy-experiment.json`. Before IO,
validate all baseline identities; reuse its verified metadata/passages/raw bytes/origin/index in
fresh task journals. Preserve corpus, paper, passage and source/version/hash identities, including
normalized seeded results. Assert each complete request equals its baseline request with only the
system suffix added before any model reservation. No original fixture, prompt or expectation changes.

Experiment results and readiness receipts bind the experiment and system hashes. A receipt for the
experimental instruction cannot qualify the original baseline policy. Inspection requires selecting
the same experiment explicitly. Keep the original result and qualifications immutable; the active
native pointer records the latest explicitly requested experiment outcome. The baseline remains
5/10 even if the new policy passes. Implement this finite helper before T011; it is not an agent loop
or a completed learner comparison. The approved instruction is frozen for later runtime only on a
10/10 actual pass, without another routine approval.

T009 counter contract: use a distinct strict `agent-counter-v1` profile, bound to the unchanged
fixed profile bytes, tokenizer/template/runtime identities, installed schema conversion and exact
five research tools plus `ModelComparison` finish schema. Count the entire bounded request and
rendered history on every call, including all earlier tool schemas/results. No delta/cache discount.
The conservative estimate combines rendered-template tokens, full-wire tokens (at least one unit
per four UTF-8 bytes), 256 fixed guard units, 16 per message and 32 per tool. This is a measured
estimate, not exact backend parity or an unqualified universal upper bound.

Accept at most 32 strict system/user/assistant/tool messages, correlated complete tool-result
groups, the pinned tool inventory, optional exact structured finish format, reasoning/streaming off,
and original 24k context/deterministic options within a 1 MiB wire bound. Reject duplicate/nonfinite
JSON, extra fields, unescaped control delimiters and altered schemas/options before admission.
Token counting/asset validation are local reads; import/doctor stay passive.

T009's explicit `agent-counter-smoke --qualify` runs four predeclared public counting shapes in one
isolated original-ceiling root: simple tool inventory, one tool result, parallel results and repeated
Unicode context with finish format. These are not the ten T010 capability decisions. Reserve before
identity/chat, inspect raw usage before public-channel checks, reconcile known/unknown usage in
finally, persist every planned/passed/failed/cancelled/not-started case, stop at the first failure,
and never execute a proposed tool. An underestimate, overrun, unknown usage or incompatible identity
prevents qualification. Save a separate versioned qualification receipt plus explicit active pointer;
never overwrite fixed qualification or original source/model/tokenizer assets.

Supporting T009 edits: a passive schema-only binding in `langchain_tools.py`, explicit counter smoke
driver in `agent_readiness.py`, CLI/default-profile lookup and packaging entries for the new profile,
and focused driver tests. Compare actual wrapper schema conversion in tests; future finish-schema or
serialization changes require a matching new qualification. No adaptive runtime is introduced.

Only after separate history/tool counter qualification and all ten public native-tool probes may
`create_agent` execute `single` mode. Add tested `single-v1` recovery/ledger/provenance allowlists.
`run --mode single`, UI selection and existing status/cancel/resume/trace/export routes then retain
safe outcomes, original limits/deadline and per-producing-call evidence membership. Do not advertise
those commands as available before their tasks pass. Keep custom Coordinate graphs/preferences out.

Human learning/semantic decisions remain separate inputs. Independent reviews never rewrite old
reports; held-out paths are neither discovered nor read by these contracts.

T024, explicitly approved on 29 October 2026, compares the 9/10 ID-copy parent against one added
query-copy instruction, exactly as recorded in `docs/investigate-query-copy-decision.md`. A distinct
`native-query-copy-experiment-v1` config pins the parent result/plan/system and original experiment
hash. Verify the parent's ID-copy lineage against its original baseline, and compare each new whole
request against its parent before model reservation. Reuse the parent's frozen corpus/raw/index
identities and normalized seeds in fresh journals. No original prompt, expectation or model argument
is rewritten; failed and successful records remain immutable. Receipts bind the combined system and
selected experiment. The old scope cannot inherit the new policy's qualification. Only an actual
10/10 pass freezes the approved combined instruction for later runtime; no additional routine
approval is needed for that freeze. Fixture results cannot qualify native readiness.

T011 record boundary, after the actual T024 native pass: accept an explicit `mode="single"` request
and pair it only with `workflow_version="single-v1"`. The default remains fixed/fixed-v1, with
identical canonical fixed request bytes. Keep unknown historical fixed workflow strings readable for
diagnostics, but deny their ledger/recovery execution. A single record with a mismatched workflow
is invalid. The ledger and generic post-compatibility recovery gate admit only the two exact pairs;
recovery retains root IDs, original deadline/ceilings and all settled/unresolved reservations.
The fixed runner must reject a single request before storage and an already stored single task
before claim/lock creation/dispatch; these minimal supporting guards in
`workflow.py` prevents accidental execution through existing CLI/API before T017. No single-mode
runtime or dispatch route is enabled by accepting the record type.

Extend provenance with a distinct `single-run-v1` schema paired only with single-v1. Fixed-run-v1/v2
remain paired with fixed-v1. Portable verification checks the task/provenance workflow equality.
Per-producing-call evidence, framework execution and durable adaptive checkpoints remain T012–T016;
this record change does not claim those capabilities. No migration is needed for JSON records.

T012 bounded runtime contract: `InvestigationRunner.propose(task_id, owner_id)` consumes an already
running, host-configured single/single-v1 root and returns an unpublished, structurally validated
proposal plus safe model/tool observations and original-ledger usage. T013 owns evidence validation
and report publication; T015 owns durable adaptive checkpoints. No CLI/API/UI single entry point or
actual-model runtime exercise is added here. Reject spent/uncertain roots until checkpoint recovery
exists; use the existing exclusive task execution lock and original deadline.

Use installed `create_agent` with five existing typed wrappers, explicit host context, and
`ToolStrategy(ModelComparison.model_json_schema(), handle_errors=False)`. Its finish schema matches the qualified six-
tool inventory. No auto strategy, retry middleware, repair, cache, hosted tracing or inherited
callbacks. The Ollama tool-choice hint is ignored by the installed adapter and grants no authority.
Async middleware validates each complete history and builds a host wire ticket; a private HTTP
transport requires that ticket, checks the SDK intent and admits at most one actual chat. Reserve
before identity/chat, recheck active/deadline/code/config/counter/native-policy gates at dispatch,
capture raw usage before SDK parsing, and settle in finally, retaining unknown consumption.

Validate full pre-SDK intent, including complete schema constraints and tool-call correlation.
Then compare actual SDK bytes with the installed typed Message/ChatRequest projection: it drops
empty values, tool-call correlation and some JSON-schema constraints. Only the already checked
full host request is forwarded, retaining all qualified constraints and tool-name history. Numeric
temperature and empty images are the other verified representation differences. Forward safe host
headers only. Native finish uses JSON-schema binding to preserve strict JSON array/tuple semantics,
then the host validates the unchanged arguments with ModelComparison; no repair/inference fallback.
Reject altered routes/stream/options/schema/messages, malformed/unknown/mixed native calls, hidden
channels and SDK argument rewriting before research dispatch. Bind each framework tool call once to
a host permit; serialize the bounded group, use the existing service's sole reservation, retain safe
results and stop on fatal/timeout/budget outcomes. Framework IDs are correlation, never permission.

Preserve one synthesis model call, 8,000 input and 512 output tokens while exploring. Each actual
request is fully counted and reserved within the original root; this eligibility reserve does not
charge fake usage or enlarge limits. When exploration would consume the reserve, make the next
eligible call synthesis-only with the same tool inventory and a trusted finish directive; reject
research proposals in that phase. If the actual full history cannot fit, stop with an unpublished
partial outcome for T013's deterministic report fallback. Bound wire/history/output by the existing
counter profile and provider limits. Escape JSON source/result delimiters as data without changing
parsed text or tool arguments. The two approved copy suffixes are fixed; the synthetic capability
base prompt is not the research system prompt. Tests use real installed framework execution and
controlled HTTP fixtures; mocked readiness is explicitly fixture-only and cannot qualify a model.

T013 evidence/publication boundary: capture a typed per-model-operation packet from the exact counted
wire before dispatch. Only matching host tool results actually present in that request contribute
passages. Paper metadata and stored-text access references do not become passage citations. Bind
packet/task/request/corpus/producer/operation/prompt hashes and exact tool correlation/results; a
later task-wide union cannot qualify an earlier producer. Bound context to ten papers/100 passages;
if it cannot fit, stop before the next model reservation and retain an explicit partial outcome.

Use a small passive `agent_evidence.py` helper for these records and pure validation so portable
inspection does not import the runtime. Factor the existing comparison validator's supplied-evidence
core without changing fixed packing/wire semantics. Preserve row conditions, units/denominators,
uncertainty and gaps. Permit the already supported conservative abstract label only for an explicitly
located ABSTRACT full-text passage, retaining its actual source type; other evidence levels stay
strict. A valid citation remains a structural check, not proof of scientific support.

`InvestigationRunner.execute` performs run, validation and publication under the same owned execution
lock. It never accepts a caller-supplied proposal as publication authority. Validate the final native
finish only against its own packet and recheck original stored passage/source bytes before publishing.
Invalid finish evidence yields a claim-free host partial with a reason; source corruption yields a
claim-free failure without contaminated excerpts. Exhausted synthesis produces a deterministic host
partial evidence inventory with explicit gaps and no generated conclusions. Cancellation prevents
publication; model-derived output requires the original active deadline. Store trace/packet/response/
provenance/report as immutable CAS objects and use existing atomic journal publication.

Add a narrow optional agent-trace hash to single provenance and a passive single-bundle verification
branch; fixed artifacts retain their existing validation path. Trace observations must match the
root reservations and per-call packet/wire; report claims cannot be revalidated against a broader
scope during read/export. Public CLI/API/UI selection remains T017, adaptive resume remains T015,
and actual-model runtime execution remains T014 after explicit compatible qualification. No GitHub
Actions workflow or remote CI is added.

T014 explicit `agent-smoke` runs one predeclared public development case from
`configs/agent-runtime-check.json`, using the hash-pinned existing frozen pilot and the unchanged
model, copy policy, tools and original root ceilings. Load compatible counter/native qualification
and verify the corpus hash before creating any run/task. Do not migrate, acquire sources or mutate
existing corpus/index/model assets. Create one fresh host-owned root with full execution context;
claim and run once under its exclusive lock, recording the safe observation before publication so
publication failures cannot discard the trace. This final observation is not a resumable checkpoint.

Retain plan, every outcome (including cancellation/error/partial), trace, original ledger usage,
report/bundle hashes and elapsed time under an ignored experiment directory. A trace exercise passes
only with known usage, actual model-selected research-tool execution, supplied passage context, a
valid native finish and a model-produced cited partial report verified by read/export. Fixture
transports are labelled and cannot pass the actual-agent gate. Scientific/semantic/source acceptance,
human prediction/explanation and the five-question comparison remain separate. No retries, prompt
retuning, model/provider changes or public `run --mode single` entry point are introduced. Refresh
current-code qualification explicitly before the actual run; preserve all earlier results.

T025 synthesis-only binding: before SDK invocation, forced synthesis narrows middleware research
tools to an empty list; the existing ToolStrategy still supplies the exact `ModelComparison` tool.
Count and forward that exact final-only wire, with unchanged system text, guard constants, original
root ceilings and host response denial. Research history may refer to the full registry, while the
current tool list must equal either the full registry or its exact final entry. The estimate's
tool-schema hash binds the supplied list; the profile binds the registry. Reject all other subsets
or mutated SDK tool lists before reservation/dispatch. A native research choice during final
synthesis still consumes its actual model usage and cannot dispatch a tool.

Counter qualification v2 requires the original four unchanged counting wires plus one declared
finish-only wire with correlated synthetic research history, all within one original-ceiling root.
Old receipts stay historical and cannot qualify the new shape. After fixture/package verification,
the separately declared one-run trial in `docs/investigate-synthesis-decision.md` preserves the failed
T014 parent and all agent criteria. No repair, prompt retuning, new evidence acquisition or general
single-mode execution is introduced.

T026 diagnostics add only strict host phase/route/status/category/payload-state/reported-count
metadata. Error bodies obey the existing JSON, identity-encoding and 256-KiB bounds; free-form
provider text and private/model channels never enter exceptions, SDK responses or traces. A matching
model tag is required to attribute error-body counters. Known counters survive independent invalid
or missing counters and later validation failures; identity/post-identity errors cannot replace chat
usage. Unknown reservations remain charged, cancellation blocks publication and no retry/repair or
new actual generation is introduced. Historical traces without diagnostics remain readable; newly
present records must validate their allowlisted schema during passive verification.

T015 durable recovery uses an explicit `single-checkpoint-v1` host record at initial, validated model
decision, verified tool-result and terminal boundaries. Bind the immutable root (owner/request/
configuration/context/limits/original times), code/lock, schema, installed runtime, profile/policy,
corpus and exact complete reservation records. Store strict public decisions/results/packets using
existing immutable CAS and `Store.save_checkpoint` publication. Constructors/imports/doctor never
provision or migrate. Existing schema 0002 already supplies all required atomic pointers/ledger;
no migration or new dependency is needed.

Installed framework serializers permit arbitrary object reconstruction by default. Avoid opaque
graph serialization: persist only allowlisted public records, reconstruct typed framework messages
and invoke installed `create_agent` with completed history. Resume remaining model-selected tool
calls through the same guarded wrapper/middleware; verified durable results are reused without
charging or executing them again. Save a model's normalized SDK correlation IDs alongside its raw
safe response, since the installed SDK may generate IDs absent from the provider response.

Explicit internal resume holds the same exclusive task lock and owner/root. Before recovery,
verify CAS/root/code/config/schema/runtime/corpus/profile/policy and exact reservation snapshot,
revalidate supplied source bytes and require the original active deadline. Any reserved/uncertain
operation or ledger change without a matching verified durable result stops before dispatch;
settled usage alone is not a replay permit. No automatic resend, retry, deadline reset, new root,
private reasoning, public CLI/API/UI selection or actual provider call is introduced here. Finished
durable results may publish without further inference; they still obey cancellation, original
source verification and deadline fallback. Historical observations are not promoted to checkpoints.

T016 verifies cooperative and cancellation-resistant in-flight model/tool work using offline
barriers. Cancellation is committed to the original owned root before signalling its execution
task; already consumed/reported usage still reconciles, while missing counters stay reserved.
No cancelled result becomes a checkpointed accepted decision or report, and no later model/tool
operation is scheduled. A late thread result is discarded even when the thread ignores stopping.
Original task deadlines, tool timeouts, synthesis reserve and exclusive execution locks remain.

Exercise atomic last-unit model/tool/input/output admission and cancellation ordering using
independent journal connections. Every explicit eligible ledger retry consumes a new operation
within the same root and at most one child may win. A retry requires a settled, non-overrun parent
with retryable outcome; uncertainty is not a retry permit. The current single runtime exposes zero
automatic retries or schema repairs, rejects caller-supplied retry permits, and retains failures.
No new retry path, public mode, provider call, migration, dependency or larger ceiling is introduced.

## T017 local controls

`run --mode fixed|single` and `POST /api/tasks` select mode explicitly; omitted mode remains fixed.
A shared public workflow dispatches by the saved request/version, never by a caller's resume mode.
Single creation/resume requires the public acceptance gate plus compatible counter/native receipts,
before creating a root or scheduling work. The recorded failed actual-agent/provider gate keeps
public single execution disabled (`single_mode_not_ready`); no setting, environment variable or
request field bypasses it. Offline tests explicitly stub that gate and qualification. Enabling real
public single execution requires a later evidence-backed acceptance change; this task does not
perform qualification, inference or claim successful-agent readiness.

`GET /api/modes` is passive, reports fixed as the default and single as blocked with a reason.
The UI displays both modes and explains disabled single execution. Status, cancellation and verified
trace/report/bundle inspection work for saved single and fixed tasks without loading current model
assets or granting inference permission. Completed single traces expose only their validated public
agent record. Interrupted tasks expose journal diagnostics, without treating a checkpoint as an
accepted report. Resume is explicit, validates compatibility before scheduling, preserves root,
deadline and usage, and repeats validation under the execution lock. Cancellation commits the
original root before signalling the in-process job. Foreign-owner reads/writes have no effects.

## T019 comparison definition

`configs/investigate-development.json` is a plan-only `investigate-comparison-plan-v1` document,
not an `EvaluationPlan` or a new runnable command. Reuse the five public development tasks from
the previously declared audit subset (dev-01/04/06/11/13), preserving their reviewed questions,
criteria, partial-pool status and exact prior fixed bundles. Hash the complete source task file,
selected canonical records, historical summary, model/counter/tool/policy/packet identities and
current code/lock. Historical fixed results are references, not matched current-code controls.

Declare five fresh matched fixed roots, five unchanged single roots and five single roots with
exactly one `search_passages` description replacement. The question, source snapshot, model,
options, arguments/results, copy policy and original root ceilings otherwise remain fixed. Derived
registry/profile/wire hashes must change and receive compatible qualification without editing the
active baseline. No variant is installed by writing this plan. Restore the baseline hashes after
the repeat, or record a separate explicit decision before any future freeze.

The present fixed runner uses `num_predict=4000`, while single uses 512. The declared matched
comparison uses 512 for both, with the original 4000 cumulative-output ceiling; implement and
verify that comparison-only fixed binding before execution. Do not silently lower the root ceiling
or present old fixed traces as settings-matched results. Predeclare consistent model/cache/backend
conditions and record unknown timing conditions instead of assuming warmth or throughput.

All fifteen planned slots start `not_started`; missing claim/task judgements and human predictions
remain null. Report support/audited, audited/total claims, reviewed/planned task outcomes, failures,
empty claims, uncertainty and charged resources independently. Partial relevance pools cannot
produce recall/nDCG. Actual-agent acceptance, compatible qualification, source/task readiness,
verified variant/alignment support and actual human inputs remain execution gates. Definition and
passive identity checks perform no model/source request, root creation or qualification refresh.

## T027 shared per-call output cap

Only trusted library construction may select `FixedWorkflow(comparison_output_limit=512)`.
The only accepted override is the integer 512; omitted keeps the exact existing 4000-token fixed
wire/configuration formula. Settings, ResearchRequest, CLI and API accept no override. A selected
cap adds a distinct configuration-hash binding to new roots/checkpoints, while original RootLimits,
creation time and deadline remain unchanged. Packing uses the smaller of that per-call cap and
remaining cumulative output capacity. Packet/provenance retain the actual admitted wire limit.

Starting or recovering with a different cap is refused before dispatch. Checkpoint packets above
the selected cap are rejected even if rehashed consistently. Recheck the configuration before
generation and publication: host configuration drift cannot dispatch new work or publish a late
result; consumed/reported usage stays recorded. Passive historical reads need no cap selection.
This engineering control neither executes the T019 comparison nor closes its variant, executor,
qualification, actual-agent, source or human gates.

## T028 isolated description binding

A trusted plan-file binding may select only T019's declared `search_passages` description leaf.
Bind the unchanged parent-file hash, original/changed registry hashes, exact old/new text and
derived profile hashes in a strict public declaration; keep its local file path outside traces.
Re-read the parent/profile identities on admission. Framework wrappers, full-history counting,
probe wires and actual guarded dispatch must use the same per-instance registry, with unchanged
arguments/results, final schema, prompts, permissions, guards and limits. Default instances and
MCP remain byte-identical; never mutate a module global or the active baseline profile.

Variant counting/native qualification and failure invalidation use a separate namespace below
`qualifications/comparison-variants/<parent-hash>/<binding-hash>/`. Baseline receipts never qualify
the variant and variant writes never activate or invalidate the baseline. Load paths remain
passive; explicit protocol helpers may support the scoped binding but this task runs fixtures only.
Native lineage checks allow exactly the declared description delta plus the already frozen copy
policy; no other schema/message/option drift is accepted.

Include the safe declaration in variant model-call observations and their strict saved-call record.
Bind its identity into root configuration and verify consistency across calls, SDK tools, counter
profile, portable trace and recovery. Preserve the existing checkpoint schema identity and passive
historical bundles; an empty checkpoint is bound through its root/profile/configuration identities.
No comparison execution, actual qualification/inference, public selection override or acceptance
pass is introduced. Restoration means proving default definitions/profiles/receipts stayed intact.

## T029 guarded comparison control

Provide explicit `comparison-check --plan ... [--manifest ...]` (passive) and `comparison-run
--plan ... --manifest ...` controls. Support the one immutable T019 parent definition, not arbitrary
evaluation paths. Reject changed parent bytes before reading dependent files; read only its known
public development task/receipt/configuration/history bindings. A separate strict execution manifest
binds current code/lock/settings, derived variant-profile bytes, five qualification hashes and
user-attributed prediction/source/cache records. References must stay below the parent's ignored
`experiments/investigate-comparison-inputs/` directory; no model-selected path or fixture override.

Check actual-agent acceptance, exact file/code/receipt/model identity, the shared 512-token cap,
unchanged limits/policy/source, and substantive non-retrospective prediction/source/cache inputs
before creating any research root or execution output. Checks never invoke a provider, warm a model,
migrate storage or create directories. Draft/missing evidence is blocked, not accepted by document
approval. Inputs establish attributed consistency, not independently observed human/source truth.

Execute the declared fifteen slots serially: alternating fixed/single baseline order per task, then
the five isolated variants. Each root receives original limits and an evaluation binding. Persist
all slots before starting and an intent before root creation; retain every partial/failed/cancelled/
not-started result. One output directory per parent refuses repeat execution or automatic recovery,
including interrupted root-creation intent; unknown links/usage are explicit, never free or resent.
Recheck pinned inputs before each new root. Cancellation, uncertainty, source/identity/code drift
or overrun stop subsequent scheduling. Preserve reported/reserved usage and independent claim/task
review denominators; empty support precision and absent task-success judgements stay unmeasured.
Do not claim latency causality from user-attested cache conditions alone. T020 actual execution
remains separate and blocked by the existing acceptance gate.

## T033 provider-reported error kinds

Keep the original `provider-failure-v1` status/category/phase and optional known counters. Add
optional literal-only `reported_error_kind` (`tool_call_parse`, `json_parse`, `template_render`)
and `reported_json_error` (`unexpected_eof`, `invalid_character`, `type_mismatch`). They describe
the provider's error prefix, not independently established root cause, location or truncation.
Unrecognized text stays absent; never retain text, raw suffix, error hash, payload/message or an
open-ended provider code. Read at most the first 256 characters of an already bounded JSON error
string, match anchored exact prefixes, and never search quoted text for a prefix.

Classify only `/api/chat` errors in the chat phase, with a validated JSON object and either a
5xx status or a 200 provider-error envelope. A missing model field is allowed for the provider's
ordinary error object; an explicitly different model suppresses classification. Counter trust
still requires an exact model tag and remains independent. Malformed/oversized/encoded responses,
identity/post-identity/validation phases and non-string or unmatched errors cannot gain a kind.

JSON details require an eligible error family and an anchored recognized JSON-fault suffix; do not
scan a tool parser's potentially private raw-output field for a diagnostic. Optional fields must
be backward compatible with old safe records, but reject invalid families/details or contradictory
phase/route/status/payload/category combinations in saved trace validation. Preserve default request
wire, root ceilings, retry behavior, safe exception text, fixed/SDK accounting and checkpoint schema.
The engineering checkpoint uses controlled responses only and grants no new actual qualification,
inference, public single acceptance, human learning, source audit or comparison completion.

## T036 diagnostic-only error envelope observer

Provide a passive observer under `scripts/`, outside normal imports, CLI/API and application traces.
Its code must be separately SHA-bound in any actual diagnostic declaration. Wrap only an existing
actual response stream; forward exact original chunks, status and headers with no eager reads or
retry. Closing must close the underlying stream. The normal adapter keeps sole authority over
validation/admission/accounting. Collect at most 262,144 bytes and classify only after clean stream
completion, eligible JSON content type, identity encoding and error status (4xx/5xx). Interrupted,
oversized, duplicate-key, nonfinite/non-object or otherwise invalid bodies expose only a fixed state.

A strict record may contain status, enum node types (missing/null/string/object/array/number/boolean),
a finite set of known top-level field names, a count of other keys, a fixed message-node path, a
matching/absent/different model flag and allowlisted structured type/exception codes. Numeric code
values are exposed only as a boolean match to the HTTP status. No arbitrary field/value, message,
error hash, raw-output suffix or private channel may be retained.

For a string message at an explicitly allowed location, consider only its first 256 characters
and only if it starts with a declared backend-style marker. Discard any suffix at raw-output or
private-channel delimiters. Emit a sorted unique set from a finite backend vocabulary, never word
order, free text, quoted values, identifiers or unknown words. Lexical mentions are not a root-cause
claim and never change permissions, retries, token trust, completion criteria or readiness. Match
a short fixed set of anchored backend exception identifiers without retaining surrounding text.

Tests must prove exact forwarding and close/backpressure, streaming/bounds/cancellation behavior,
JSON robustness and private-canary exclusion for string/nested/unknown envelopes. No provider/model
request, qualification write, acquisition, provisioned model, package/dependency change or public
single activation belongs to this offline checkpoint. Any later actual use needs a new bounded
plan, original failed-root preservation and original cumulative limits; no saved wire replay.

## T038 opaque scalar and one encoded envelope

The T037 envelope has only an opaque error string. Extend the diagnostic helper, not production
traces, with fixed exception codes for exact standard-library scalar errors (map lookup, numeric
string conversion, allocation) and narrowly anchored vector/string range prefixes. Inspect no more
than 256 characters for framing; strip only leading ASCII whitespace within that bound. Exact
scalar matches require the entire scalar to fit the bound, so a private/unknown suffix cannot
be accepted as an exact exception. These labels describe a provider report, not a cause/location.

An error/message string beginning with an object delimiter may be decoded once, under the same
size/duplicate/nonfinite/depth robustness. Emit only a nested fixed `EncodedFields` record using
the existing field-shape/term/code vocabulary. No second encoded layer, private content path, raw
string, new free-form key/value or error hash is permitted. Invalid wrapped JSON is only a fixed
message-form label. Preserve old v1 records; new records identify the diagnostic v2 schema.
All byte/stream/accounting/privacy/passivity guards from T036 remain. This checkpoint is offline
only, changes no package/protocol/qualification, and does not authorise a new generation by itself.

## T042 separately identified compact synthesis

Provide only two internal synthesis selections: `baseline` (default) and `compact-v1`. Baseline
system/final instructions and configuration hashing remain byte-compatible with the frozen
comparison. Compact appends one fixed output-economy instruction only during forced synthesis;
first research request/history, full registry, final-only schema, 512 output cap, original root
limits and evidence/publication validation remain unchanged. Never accept free-form instructions.

Compact task configuration includes a domain-separated selection name and exact suffix hash.
Wrong selection/configuration rejects start/recovery before dispatch. Development-check results
identify the candidate and suffix hash; candidate success never accepts the baseline/T019 parent.
Normal counter/SDK/trace/checkpoint agreement and unknown usage apply, with no retries or argument
repair. Omit optional defaults only through the existing strict ModelComparison validator; no
invention of missing claims, references, gaps, source support or human review is allowed.

## T044 isolated final-call allocation

Add only the internal `synthesis-1024-v1` selection. Original baseline and compact-v1 keep 512
per call and unchanged configuration bytes; the new selection uses baseline final instructions,
512 for research and 1,024 for forced synthesis. Bind both allocations and the exact instruction
hash into configuration/check evidence. No public/default/frozen-comparison acceptance is implied.

Use 512+1,024 as the research-plus-synthesis output admission reserve; an unavailable 1,024 final
allocation stops with no dispatch/fallback. Every selected allocation must agree across counted
wire, SDK options, context check, durable reservation, unknown charge and overrun validation.
Root limits/deadline, schemas, source/quality checks and old records remain authoritative.

Counter default remains capped at 512. Only an explicit 1,024 ceiling and exact finish-only tool
shape may count larger output allocation; reject arbitrary ceilings, full registries or values
above it. Keep the unchanged input profile/guards, count actual wire bytes and verify that output
allocation alone does not change rendering. No hidden retry, repair or post-failure budget change.

## T046 final bounded allocation value

Extend the internal allocation family with only `synthesis-2048-v1`, using original final
instructions and 512 research/2,048 forced synthesis inside the original 4,000 root and deadline.
Preserve baseline/compact/1,024 identities and all T044 guards. Counter permission 512/1,024
cannot admit 2,048; explicit 2,048 remains final-only, with larger/arbitrary values denied.
Use the same configuration/wire/SDK/context/ledger/recovery invariants. Do not add a public knob,
implicit fallback, automatic allocation sweep or acceptance from software/qualification passes.

## T048 source-derived native error prefix

The passive helper may recognize the exact hyphenated `llama-server` backend marker and two
source-derived fixed reported-site codes (invalid native arguments and native chat wrapper).
Classify `unexpected_eof` only for an entire <=256-character argument-assembly error matching a
quoted/escaped name slot and exact fixed EOF suffix. Discard that slot and all private/raw text;
lookalikes, extra suffixes, malformed quotes and overflow cannot gain the narrower fault.

Preserve every T036/T038 byte/stream/accounting/privacy bound. New sidecar metadata uses v3, with
v1/v2 compatibility and optional `json_fault`; no application/qualification/permission/gate change.
No new generation or allocation trial is included. Any actual observer use needs its own pinned
bounded declaration, old outcome preservation and full native-evidence validation if reused.

## T050 findings finish-view design and T051 foundation

`findings-v1` is an opt-in fixed view of native ModelComparison arguments, retaining original
completeness rules, up to three bounded findings/gaps, original evidence levels/unique IDs and
bounded qualifiers/uncertainty. Original ModelComparison AND producer/source validation still run.
No repair, silent factual omission, task-criterion relaxation or allocation increase is allowed.
Default full registry/profile and frozen T019 remain unchanged; schema novelty is explicitly bound.

The first bounded task is passive schema/binding and counter/profile construction with a distinct
qualification path. Fix canonical schema/tool/profile hashes, reject arbitrary schema and unsupported
mixed description variants, preserve five research tool definitions and default byte identities.
Imports/doctor/path calculation never create data, contact providers, migrate or provision.
T051 includes no runtime selection or qualification write. Portable binding/provenance/recovery,
SDK/view/full validation and native-policy delta inspection must follow before actual use. Full
compatibility risks and dependency order are in docs/investigate-finish-schema-decision.md.


## T056 conditional synthesis view and T057 foundation

The separate findings-on-synthesis-v1 policy keeps the original full registry during research and
uses the existing bounded ModelComparison native definition only for host-forced synthesis.
Full ToolStrategy setup remains authoritative; a same-name response_format override does not
replace its cached tool. A candidate binder must validate the original full cached schema and
restrict only the admitted native synthesis representation, preserving exact intent/SDK projection/
counted-host forwarding and bounded plus full/source validation. Early full finishes remain full.

The first bounded task introduces a distinct agent-counter-synthesis-v1 profile and self-contained
synthesis-finish-binding-v1 with full research, bounded final, full framework and bounded model
schema hashes, common existing guards and an independent canonical identity. Explicit finish_policy
selection denies old findings/description mixes. Counter tools stays full; synthesis_tools is the
bounded-only set for this policy. Only exact full research or bounded final requests can count;
legacy full-final-only/altered shapes do not inherit new permissions. Path calculation uses a
separate synthesis-finish-variants binding namespace and creates nothing. T057 does not activate
runtime or qualify a model. Portable phase binding, both native gate phases and runtime/package
verification follow as T058–T060; docs/investigate-synthesis-view-decision.md is the scoped design.

## T059 two-phase native readiness

Conditional candidate research retains all ten original probes and full research wires. Its
supplemental synthesis phase selects only native-finish, native-after-result and native-injection
from the immutable original ten-probe plan, preserving prompts/seed snapshots/expectations and
128-output ceilings. Append original host FINAL and expose only the bounded finish definition;
host seed reads remain charged, and proposed research calls are never executed in this phase.
Comparison may restore only those two declared final deltas for inspection, never for counting
or dispatch. Original research comparisons require exact wires without schema restoration.

Use native-capability-qualification-v1 for original-ten research receipts under the conditional
binding namespace. Use distinct native-synthesis-capability-qualification-v1 receipts under its
synthesis-final subdirectory, including exact three IDs, phase-plan hash and producing research
result hash. Bind source plan, policy, full counter profile, model identity, code/lock and exact
phase wire. Replacing the original result invalidates its supplemental receipt. Missing, stale,
fixture-only, failed or mixed phases cannot admit a root; a supplemental receipt cannot occupy
the original-ten slot. Unknown/overrun usage invalidates the candidate counter at its root namespace.
Both native gates and counter readiness are mandatory for every conditional runtime admission.
Internal driver evidence declares the separate policy and original acceptance scope; public
single admission and actual-model acceptance are unchanged by software verification.

## T062 explicit final-description guidance

The separate findings-on-synthesis-limits-v1 policy retains the same native bounded schema,
original full research registry and SYSTEM/FINAL/options/ceilings. Only its bounded native finish
description appends the fixed guidance in docs/investigate-synthesis-cardinality-decision.md.
Pair it strictly with agent-counter-synthesis-limits-v1; original v1 profile/policy bytes and
interpretation stay unchanged. Bind exact final registry, profile and portable policy identities;
reject arbitrary text, cross-pairs and mixed variants. Separate binding-hash namespaces prevent
receipt inheritance. Host validation still rejects four gaps under maximum three; there is no
normalization, repair or limit increase. Count actual chosen bytes, preserve SDK intent/projection/
host forwarding and require both fresh native phases before an agent. T063 is passive foundation;
runtime and distribution verification follow before any separately declared generation.

## T067–T070 explicit incomplete-comparison gaps

The separate findings-on-synthesis-gaps-v1 / agent-counter-synthesis-gaps-v1 pair adds only T067's
fixed conditional-gap suffix after the existing limits guidance on bounded forced synthesis.
Research, SYSTEM/FINAL, raw/full schemas and ceilings remain exact. Partial/insufficient still
require non-empty explicit gaps; complete outputs may omit gaps. Qualifiers/uncertainty never
repair a missing array after generation. Exact counting/phase/binding identities, mandatory
original-ten/supplemental-three readiness, source/usage/recovery authority and old interpretations
remain unchanged. Software and installed distribution checks are complete; new actual readiness
is absent. Old T066 native passes cannot qualify the new profile or accept its failed agent. T071
requires a separate fresh bounded declaration/new frozen harness; no public/default/T019 or
source/semantic/human/release acceptance follows from T070.
