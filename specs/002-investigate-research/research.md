# Investigate design research — 27 October 2026

Investigate is active following explicit user scope approval on 27 October 2026. The interrupted
research is retained below, followed by fresh review findings. Candidate versions still require
actual locked resolution and installed-source verification before implementation relies on them.

Read-only research was performed by two agents as required by the planning skill. No dependency
installation, model inference, asset change or protected evaluation inspection occurred in that
research. Current metadata candidates are not a claim that dependency resolution/imports succeeded.

## Model integration and version candidates

Decision: begin with `langchain==1.4.7` and `langchain-ollama==1.1.0`, subject to locked resolution
retaining the existing runtime dependencies. Verified official metadata candidates include
`langchain-core==1.7.0` and `ollama==0.6.3`; preserve the actual resolved graph, not guessed transitive
pins. Current Python 3.12/Pydantic 2.14/HTTPX 0.28 requirements are metadata-compatible. Actual
resolver/import/installed-source checks are an implementation gate. MCP is added at its parity task,
not as an unused dependency during the first model integration.

Sources: [LangChain metadata](https://pypi.org/project/langchain/),
[Ollama integration metadata](https://pypi.org/project/langchain-ollama/),
[core metadata](https://pypi.org/project/langchain-core/),
[Ollama SDK metadata](https://pypi.org/project/ollama/).

Decision: first test a two-message structured protocol call using the fixed adapter's exact packet,
model, format and options. Inject a host-owned async HTTPX transport; deny synchronous provider
requests. Set initialization validation off, reasoning off and explicit `stream=False` on invocation.
`disable_streaming=True` alone does not prove a nonstreaming provider body. Do not invent a
`max_retries` setting the integration does not declare, and do not use retry wrappers/middleware.

The verified integration constructs both sync/async Ollama clients. Configure proxy-environment
use and redirects off with bounded timeouts. The SDK reads `OLLAMA_API_KEY` even when proxy trust
is disabled; the forwarding transport must allowlist safe outbound headers so ambient authorization,
cookies or other client headers cannot leak. Inspect raw bounded response bytes/counters before SDK
normalization. Reject unexpected routes, tools/history/streaming in the first protocol transport.

Source: [tagged ChatOllama implementation](https://github.com/langchain-ai/langchain/blob/langchain-ollama%3D%3D1.1.0/libs/partners/ollama/langchain_ollama/chat_models.py),
[Ollama Python implementation](https://github.com/ollama/ollama-python/blob/v0.6.3/ollama/_client.py).
Tagged source and installed source must be compared during implementation before relying on this.
Alternative rejected: a plain ChatOllama import/invoke outside admission would bypass the ledger.

## Token and native-tool qualification

Decision: retain the existing Qwen tokenizer/assets, but do not reuse fixed-format qualification as
proof of tool/history counting. `QwenCounter.frame` accepts only system+user; new role histories,
function schemas/results and repeated context require a separate profile and complete-request count.
Count before each actual dispatch, reserve maximum output and reconcile raw reported counters.
Any underestimate is recorded as an overrun, stops work and blocks qualification; exact parity is
not claimed. Ten declared public capability prompts precede orchestration, with actual native-tool,
finish and unknown-tool behavior recorded. No automatic model switch or download.

Alternative rejected: counting only the new user question or relying solely on framework callbacks.
A two-message integration smoke is useful implementation evidence but cannot qualify an agent loop.

## Shared tools and real MCP

Decision: implement one strict host-bound tool service used by direct, framework and protocol routes.
Owner/root/corpus/mode and operation identity are injected by the trusted host, not selected in public
arguments. Expose five approved tools only. Frozen fetch returns typed unavailable without source
acquisition. Real stdio negotiation/discovery/calls test canonical payload/error parity.

Current official candidate `mcp==2.3.0` uses `MCPServer`, `Client` and `StdioServerParameters`.
Its high-level `Client.call_tool` can automatically resume input-required rounds and retry header
mismatch after discovery. Prefer the low-level negotiated session's single-send call with unsupported
continuations/claimed results disabled. Independently enforce admission at the server for every
actual execution; protocol request IDs/client headers are not authenticated ownership. Bounded
initialization/discovery is explicit control-plane traffic, not unlimited hidden research execution.

Sources: [MCP metadata](https://pypi.org/project/mcp/),
[stdio client](https://py.sdk.modelcontextprotocol.io/client/transports/),
[high-level client](https://py.sdk.modelcontextprotocol.io/api/mcp/client/),
[session behavior](https://py.sdk.modelcontextprotocol.io/api/mcp/client/session/),
[context](https://py.sdk.modelcontextprotocol.io/handlers/context/).
Alternative rejected: copying legacy v1 examples or assuming one high-level call is one execution.

## Host context, persistence and replay

T015 implementation review (30 October 2026): installed `BaseCheckpointSaver` persists generic
channel values/pending writes; `JsonPlusSerializer` defaults to permissive object reconstruction
unless restricted. The current application already owns an atomic CAS checkpoint pointer and exact
reservation journal. Select a strict public-boundary host checkpoint with typed message rehydration
into `create_agent`, rather than adding a generic saver or serializing opaque runtime/exception
objects. This updates the earlier candidate below without weakening durable replay requirements.
Save accepted SDK call IDs explicitly, reuse only verified outputs and stop on unmatched reservations.
No new package, database table or automatic migration is justified for this checkpoint.

Decision: bind trusted context through framework runtime/closures and a host-selected thread ID.
Use task-scoped persistent checkpoints, explicitly initialized; the existing Store/BudgetLedger stays
authoritative for ownership, budgets and transitions. A framework checkpoint is not a resource grant.
Check code/config/schema/root identity and original deadline before replay. Reuse a verified saved
result only if durably recorded; a reserved/uncertain dispatch without output must stop safely rather
than rerun. Persisted framework messages must contain only bounded public channels, not private reasoning.

The existing `BudgetLedger._active`, `Store.recover_task`, `ResearchRequest` and provenance assume fixed
execution. Add an explicit tested allowlist/version for single mode; do not remove compatibility checks.
Dependencies/checkpointer APIs are verified at their task before selection. No custom coordinator or
long-term memory is introduced.

Sources: [LangChain runtime](https://docs.langchain.com/oss/python/langchain/runtime),
[persistence](https://docs.langchain.com/oss/python/langgraph/persistence),
[replay](https://docs.langchain.com/oss/python/langgraph/checkpointers#replay).

## Engineering versus scientific/learning gates

Decision: follow the working fixed-baseline entry gate for bounded engineering while retaining all
open human gates. See [sequencing](../../docs/engineering-sequencing.md). Five-question tuning/quality
experiments require reviewed inputs; actual explanations/predictions cannot be authored as learner
mastery. No plan choice resolves those missing human inputs by changing an acceptance threshold.

## Resumed planning after explicit scope approval

The user approved activation on 27 October 2026 after the concrete readiness handoff. The two fresh
read-only planning reviews reconfirmed the first integration and later MCP boundaries. New details:

- Ollama SDK 0.6.3 emits top-level empty `tools: []`; installed-wire fixtures must identify the exact
  minimal normalization. Forward the original admitted host bytes only after validating SDK intent.
- Explicit `stream=False` is required even for `ainvoke`; raw thinking can disappear during SDK/
  framework normalization. Capture/validate raw channels and usage before it, preserving known usage
  if normalization fails.
- Empty callbacks alone do not disable environment-enabled tracing. Explicitly disable LangSmith
  tracing and isolate inherited runnable context; test synthetic ambient credentials/tracing flags
  with all alternate network paths denied. No hosted tracing is required.
- Middleware may call a handler zero/one/multiple times. The authoritative permit is at actual IO,
  not callback invocation count. A single-call guard rejects an SDK retry without another reservation.
- MCP 2.3.0 declares a separate `httpx2` dependency and high-level continuation/relist behavior.
  Defer it to the parity task; pre-negotiate/discover, disable unsupported continuations and admit
  server executions independently. Existing fixed-only version checks require explicit tested
  single-mode allowlists later.

Fresh primary sources: [ChatOllama tagged source](https://github.com/langchain-ai/langchain/blob/langchain-ollama%3D%3D1.1.0/libs/partners/ollama/langchain_ollama/chat_models.py),
[SDK source](https://github.com/ollama/ollama-python/blob/v0.6.3/ollama/_client.py),
[tracing context](https://docs.langchain.com/langsmith/trace-without-env-vars),
[custom middleware](https://docs.langchain.com/oss/python/langchain/middleware/custom),
[MCP tagged dependencies](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/v2.3.0/pyproject.toml).

Post-design constitution check: no principle exception. All authority remains host-owned; fixed
history and original limits remain unchanged. Unknown actual dependency/serializer behavior is an
explicit first-task verification, not an unresolved product choice or a reason for a silent upgrade.
