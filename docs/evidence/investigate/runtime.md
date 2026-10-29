# Bounded framework proposal runtime — 30 October 2026

T012 is implemented and verified with the installed LangChain/Ollama stack and controlled HTTP
fixtures. `InvestigationRunner.propose` consumes a fresh, already running, host-configured
single/single-v1 root. It returns an **unpublished structural proposal**, safe call/tool observations
and usage from the original ledger. Citation/evidence validation and report publication remain
T013; durable adaptive checkpoints remain T015. No single-mode CLI/API/UI entry point is enabled.

The user reiterated that GitHub Actions workflows must not be created. This is now explicit in
`AGENTS.md`. The previously tracked workflow had already been removed in commit `03519c8`; no
`.github` files are tracked or created by this checkpoint. Verification stays local.

## Runtime and admission

The runtime uses actual `langchain.agents.create_agent`, the five existing typed tool wrappers,
explicit host `ToolContext`, and a native ToolStrategy finish. Automatic structured-output repair
is disabled with `handle_errors=False`; no retry/fallback/summarization middleware is installed.
The approved ID-copy and query-copy suffixes remain unchanged. Research uses its own trusted system
prompt; the synthetic native-capability base prompt is not reused as a research instruction.

Before each model call, middleware checks the root/context/history and creates a full counted host
request ticket. A private async transport requires the ticket, validates route/body and permits at
most one chat. The host reserves before identity inspection and provider dispatch, rechecks active
state/deadline/code/configuration/counter/native-policy identities, and reconciles in finally.
Known usage survives SDK/schema failures; unknown usage remains reserved and blocks counting
qualification. No ambient SDK credentials or tracing headers are forwarded. Sync inference is denied;
cache, streaming, hosted tracing and inherited callbacks are disabled or isolated.

Each model-proposed tool call receives a host-bound permit after native argument validation. The
bounded group executes serially through the real framework wrappers and the existing shared service;
that service owns the sole atomic tool reservation. Tool IDs provide correlation, not permission.
Fatal/timeout/budget outcomes stop the graph without automatic repair or retry. Reusing a tool/model
permit cannot cause another dispatch. A second proposal run over spent/uncertain usage is refused
until compatible adaptive checkpoint recovery exists; no fresh root, deadline or allowance is made.

Exploration preserves eligibility for one synthesis call, 8,000 input and 512 output tokens. This
reserve neither records fake consumption nor expands limits. If exploration would consume it, the
next eligible request receives a trusted synthesis-only directive with the same six-tool inventory;
research calls in that phase are refused. Every actual request is fully counted and reserved. If
its history cannot fit, the runtime stops with an unpublished partial outcome for T013's deterministic
fallback. Default ceilings remain 12 tools / 10 models / 20k cumulative input / 4k output / 120 seconds,
with 10-second tool timeouts. Provider output is bounded to 512 per call under the existing profile.

## Installed-source findings and compatibility guards

The checked versions remain LangChain 1.4.7, langchain-core 1.7.0, langchain-ollama 1.1.0 and Ollama
SDK 0.6.3. No dependency or lock version changed. The review used their installed source directly:
`langchain/agents/{factory,structured_output}.py`, middleware types,
`langchain_ollama/chat_models.py`, `ollama/{_client,_types}.py`, and
`langgraph/prebuilt/tool_node.py`.

- `ToolStrategy` defaults to repairing invalid output. Explicit `handle_errors=False` prevents it.
  JSON-schema binding produces the exact already qualified ModelComparison native tool schema.
  The host validates the original JSON arguments with `ModelComparison.model_validate_json` before
  SDK parsing and validates the structured result again afterward. This preserves strict JSON array/
  tuple semantics; no free-text JSON action fallback or argument repair is used.
- The SDK drops some JSON-schema constraints, tool correlation fields and empty message values.
  A pre-SDK guard validates the complete original schemas/messages/options first. The HTTP guard
  then compares bytes semantically against the verified typed Message/ChatRequest projection. Only
  the fully counted host wire is forwarded, retaining its complete qualified schemas and tool-name
  history. Removal of an otherwise dropped nested schema constraint is denied before reservation.
- ChatOllama can parse string-encoded JSON inside tool arguments and generates fresh correlation IDs.
  Raw arguments are strictly checked before parsing, and names/arguments/usage must match the SDK
  result exactly afterward. A valid query string that the SDK turns into an array is rejected before
  research tools execute. ToolStrategy's tool-choice hint is ignored by this installed adapter and
  does not alter the provider wire or grant host authority.
- ToolNode can turn some invocation errors into model-visible repair messages. Raw admission and
  host permits precede it; host failures stop outside that conversion path. Tool wrappers retain their
  common-service validation and isolated tracing context.
- The installed chat-model aggregation can mask an internally cancelled task with an AttributeError.
  The host records interruption independently of framework output, propagates cancellation, withholds
  proposals, retains unknown reservations and marks the root cancelled. A cancelled graph cannot
  become a successful proposal because the framework swallowed the cancellation.

Frozen source/result JSON delimiters are escaped in model-facing history without changing parsed
text, evidence identity or tool arguments. The injection fixture preserves the original malicious
text, denies its requested shell tool and leaves the owned root/limits unchanged.

## Agent-run verification

- **32 installed-framework HTTP-fixture checks pass**: normal two-tool-to-finish execution; complete
  pre-/post-SDK intent; stream/model/options/history/tools/images/schema-constraint mutation denial;
  private/unknown/mixed/malformed native output; SDK argument rewriting; truncated output;
  known/unknown/overrun usage; synthesis-only admission and exhausted capacity; separate last-unit
  tool charges; cancellation; duplicate forward; route mutation; sync denial; passive readiness;
  frozen source injection; and model/input/output synthesis-reserve thresholds.
- **440 Python tests pass**, one actual-model test deselected. Ruff lint/format and strict mypy
  (43 modules) pass. JavaScript syntax and three existing UI fixture checks pass.
- The rebuilt wheel has the same package source identity as the checkout. Installed passive doctor,
  packaged assets, empty UI and explicit temporary migration pass. Runtime imports/construction and
  absent-task rejection create no data directory and perform no network/process work; inspection
  runs with network/process creation denied. Prior-code native qualification reuse is rejected.
  The existing isolated locked dependency environment was reused; only the project wheel changed.
- All 15 historical development bundles and 127 review-packet hashes verify. All 165 original/ID-copy
  experiment files retain their hashes, and the approved query-copy 10/10 result still matches its
  immutable receipt. Original summary SHA-256 remains
  `8265b7a1ee426175a49c704cca238a8a01ec35074486c0183ac809da45ab7cd9`; lock remains
  `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.

No actual-model runtime inference or live-source acquisition was performed here. Fixture readiness
is explicitly stubbed, and outputs are labelled fixture evidence. This is software-boundary evidence,
not model/scientific quality or learner mastery. Browser/container checks and remote CI were not run;
no GitHub Actions workflow was added. All source, human-learning, scientific and release gates remain
separate and open. Explicit code-compatible counter/native qualification is still required before
T014's actual-agent exercise after T013 passes.

T013 is next: exact supplied-evidence membership per producing model call, validated citations and
structured comparison output, and deterministic partial evidence reports. T015–T017 retain adaptive
persistence/recovery/cancellation drills and supported user controls. The internal proposal runner
is not advertised as an end-to-end research service.
