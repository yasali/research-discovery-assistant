# Investigate engineering readiness — 27 October 2026

This records the pre-activation preparation snapshot. The subsequent explicit user approval
activated Investigate; see [the transition](engineering-sequencing.md). This snapshot is not an
implementation or native-tool pass.
`specs/001-discover-research` remains active under [AGENTS.md](../AGENTS.md). The separate
[Investigate specification](../specs/002-investigate-research/spec.md) and incomplete plan remain
inactive. The user's latest “approve and continue” authorizes continued work; it does not supply
new source/claim/task-success judgements or learner explanations.

## Observed foundation

Discover checkpoint `642fdc7` implements the fixed baseline with v3 abstract-context guards,
historical v2 inspection, host-owned accounting, frozen source services and separate review reads.
Its recorded checks are 220 passing Python tests, three isolated rendering checks and two separate
public v3 model protocol probes. Scientific acceptance and T013/T023/T028 remain open; these are
not prerequisites to claim a software test pass, and a software pass does not close them.

The current environment reports Pydantic 2.14.1, HTTPX 0.28.1, FastAPI 0.162.0, SQLAlchemy 2.1.6
and tokenizers 0.23.3. LangChain, langchain-ollama and MCP are not installed. Lock SHA-256 remains
`ce9281583e5400203e3a013c4fa13259fe27468510a4019b7110b4bd36d3f735`.
No project dependencies, model assets, active-feature file or runtime source were changed during
this readiness inspection.

One bounded read-only `POST /api/show` to the existing loopback Ollama endpoint returned declared
capabilities **tools, thinking, completion** for `qwen3:4b-instruct-2507-q4_K_M`. It performed zero
inference calls. The response was bounded to 256 KiB with a ten-second timeout, no environment
proxy and no redirects; only the capability names were retained. This is provider metadata, not
proof of native tool behavior, LangChain compatibility or the ten-prompt capability gate.

The current [ChatOllama documentation](https://docs.langchain.com/oss/python/integrations/chat/ollama)
documents `bind_tools()` for compatible tool-capable models. The
[agent documentation](https://docs.langchain.com/oss/python/langchain/agents) identifies
`create_agent` as the model/tool loop. Neither establishes adequacy of this particular local model.
The existing draft's candidate releases are still published:
[LangChain 1.4.7](https://pypi.org/project/langchain/1.4.7/) and
[langchain-ollama 1.1.0](https://pypi.org/project/langchain-ollama/1.1.0/).
Actual resolution against the current lock, installed-source review and behavioral checks remain
required; no successful compatibility resolution is claimed from package metadata.

## Concrete next scope

If engineering moves to Investigate, complete the existing Spec Kit plan, data model, interface
contracts, dependency-ordered tasks, quality review and cross-artifact analysis before runtime work.
Keep Discover's acceptance record open and its fixed mode supported. Record the scope transition
explicitly in feature selection and project instructions; do not silently infer it from a passing test.

The first runtime contract should be the guide's bounded two-message model integration:

- Read the approved Investigate artifacts, current model profile, packet/qualification contracts,
  existing adapter and ledger. Preserve the v3 fixed baseline and old run bytes.
- Resolve the explicitly chosen LangChain/Ollama packages with minimal required lock changes;
  inspect the exact installed provider/HTTP behavior before relying on retry or middleware claims.
  MCP installation and adaptive orchestration belong to later dependent tasks.
- Implement only the narrow guarded integration and its boundary tests. The host validates the
  actual serialized request, reserves before each provider attempt, reconciles raw usage and denies
  unadmitted routes, synchronous/streaming escape paths, implicit retries and ambient credentials.
- Run one separately recorded public two-message integration check under an isolated root and the
  fixed adapter's declared model/prompt/settings. Retain differences and failures; no source claims
  or native-agent qualification can be inferred from that check.

Do not reuse fixed two-message token qualification for role histories, tool schemas/results or
repeated context. A separate counter profile and ten declared actual native-tool probes must precede
open-ended `create_agent` runs. Tools must use the same registered-ID source policy and root ledger
through direct, wrapped and real initialized MCP routes. Native inadequacy must remain a technical
stop, without an automatic model download/switch or a JSON fallback counted as framework completion.

The guide's eight learning records, reviewed five-question/one-variable exercise, final architecture
decision and release remain separate evidence gates. Preparing this handoff supplies none of them.
