# Implementation Plan: one bounded Investigate agent

**Active engineering scope**: The user explicitly approved the Investigate transition on
27 October 2026 after the concrete readiness/first-task handoff. Complete design/contracts/tasks
and analysis precede implementation. Discover remains the default supported mode and its research
acceptance remains open. Planned components below are not claimed as implemented.

The [post-Discover readiness snapshot](../../docs/investigate-readiness.md) records the current
v3 baseline, declared local-model capabilities and concrete first runtime contract. The subsequent
user approval activates this feature; the snapshot itself is historical preparation evidence.

**Branch**: No new Git branch created; setup reports logical feature `002-investigate-research`.
**Date**: 2026-10-27 | **Spec**: [spec.md](spec.md)

## Summary

Keep Discover as the default fixed baseline. First map its boundaries, resolve compatible model
integration dependencies and execute an admission-controlled two-message protocol smoke. Then add
a common strict tool service, wrapper/real-MCP parity, a separately qualified tool/history counter
and ten actual native-tool capability probes. Only then integrate bounded `create_agent`, persistent
recovery and local controls. Reviewed experiments and actual human learning evidence remain separate
later tasks. Every stage is independently checked before the next dependent stage begins.

## Technical Context

**Language/Version**: Existing CPython 3.12.14, uv 0.12.5, Spec Kit 1.1.3 unchanged.
**Primary Dependencies**: Existing locked FastAPI/Pydantic/HTTPX/Jinja2/SQLite services. Actual T002 resolution: LangChain 1.4.7, langchain-ollama 1.1.0, langchain-core 1.7.0 and
Ollama SDK 0.6.3, preserving all existing locked versions. MCP 2.3.0 is now pinned and verified through T008 private stdio parity. LangChain's transitive
LangGraph runtime is distinct from the later custom Coordinate topology.
**Storage**: Existing Store/BudgetLedger/CAS artifacts. T015's installed-version review selects
strict host-owned public-boundary checkpoints and reconstruction of `create_agent` message state,
instead of serializing opaque framework objects. Existing atomic checkpoint pointers and reservation
records suffice; no new database schema or migration is required. No preference/feedback store.
**Testing**: Existing Ruff/format/mypy/pytest and new contract/admission/parity/replay cases. Actual
integration/capability/agent checks are explicit, separately marked and not default pytest work.
**Target Platform**: Local macOS/Python first; existing installed-wheel/container checks preserved.
**Project Type**: One existing Python CLI/API/UI package with new narrow integration modules.
**Performance Goals**: Measure integration and agent behavior within the original ceilings; no speed
or quality superiority is assumed. Warm/cold behavior is recorded before later comparison freeze.
**Constraints**: One original root ledger; 12 tools / 10 models / 20k input / 4k output / 120 seconds,
10-second tool timeout bounded by remaining time. No hidden retries, proxy/credential egress,
public listener, automatic source/model acquisition, private reasoning or arbitrary fetch tool.
**Scale/Scope**: One local researcher; frozen 50/5 pilot; fixed and single modes. Human reviewed inputs
are required before the five-question exercise. No held-out access or multi-worker orchestration.

## Constitution Check

| Principle | Design / post-design check |
| --- | --- |
| I: inspectable evidence | Same verified source store and producer membership checks; strict tool/result schemas; private reasoning excluded. Structural checks remain distinct from semantic support. |
| II: permitted reproducible sources | Registered IDs only, frozen missing text unavailable, identical policy at direct/wrapped/MCP boundaries; no new acquisition authority. |
| III: one host resource budget | Admission at actual transport/tool dispatch, raw usage reconciliation, server-side MCP admission, explicit retry audit and replay fences. Original deadline/unknown usage survive recovery. |
| IV: distinct lifecycles | Task-only checkpoints and explicit learning/evaluation records; no long-term preference store or automatic feedback training. |
| V: specifications and measured architecture | Working fixed baseline retained; spec/design/tasks/analysis precede code. Native-tool and actual integration gates precede agent runs. Quality/learning/release gates stay open until evidence exists. |

No constitutional exception. Planning resolves technical choices without claiming installed behavior.
The gates are rechecked after design: implementation tasks explicitly test each boundary; unknown
runtime capability is a required probe outcome, not an unresolved product requirement.

## Project Structure

```text
specs/002-investigate-research/
  spec.md, plan.md, research.md, data-model.md, quickstart.md
  contracts/interfaces.md, checklists/requirements.md, tasks.md, analysis.md
src/research_assistant/
  adapters/langchain_model.py        # guarded two-message integration first
  agent_tokens.py                    # separate tool/history counter/qualification
  research_tools.py                  # strict host-bound shared service
  langchain_tools.py, mcp_tools.py    # thin wrappers, no policy copies
  investigate.py                     # bounded framework loop + runtime context
  agent_state.py                     # durable replay fences/checkpointer boundary
  contracts.py, budgets.py, storage.py, tracing.py
  cli.py, api.py, templates/index.html, static/app.js
configs/agent-profile.json           # only after profile identity is actually tested
scripts/                            # explicit protocol probes where appropriate
 tests/contracts/, tests/unit/, tests/integration/, tests/recovery/, tests/real/
docs/evidence/investigate/, docs/learning/investigate/
```

The paths above are planned, not runnable capabilities. Existing fixed modules remain the authority
for source and ledger behavior; single mode receives an explicit compatible version, not a bypass.

## Design phases

1. Boundary map and first bounded contract. Preserve pending human evidence.
2. Dependency resolution/source inspection and a guarded two-message integration transport. All
   SDK traffic crosses route/body/header/size/time/admission controls. Deny synchronous inference;
   explicitly disable streaming, validate actual serialized packet, reserve before IO and reconcile
   raw counters even on failures/cancellation. Preserve safe public response only.
   The common adapter owns reservation, identity checks and reconciliation. A narrow dispatch-result
   hook retains known raw counters when the SDK rejects/changes a response. The framework validates
   installed serializer differences then forwards the admitted host bytes, strips ambient headers,
   isolates inherited runnable context and explicitly disables tracing/cache/callbacks.
3. Shared five-tool service with host context; exact direct/framework/real stdio MCP parity. Server
   independently admits execution; disallow hidden SDK continuation/retry paths. No arbitrary tools.
4. Tool/history request counter and qualification, then ten public actual-model capability probes.
   Model inadequacy is an explicit stop before orchestration; no automatic alternative provider.
5. Explicit single mode/version contracts, pre-dispatch framework middleware plus transport guard,
   bounded structured final output and authoritative evidence validation. No schema-repair escape.
6. Persistent task checkpoint/replay fence, cancellation/crash drills and CLI/API/UI controls.
   Status/trace/export reads remain passive; old fixed artifacts retain exact stored bytes.
7. Observable trace and human learning handoff; reviewed five-question/one-variable comparison only
   after actual source-grounded inputs. Preserve all planned, partial, failed and cancelled outcomes.
8. Full checks, installed packaging, convergence and truthful acceptance/gate records.

## Verification Strategy

Write meaningful boundary tests before admission/tool/recovery behavior. Test zero dispatch at every
rejection, last-unit races, raw usage overrun/unknown counters, sync/stream/route/header controls,
actual MCP server-side accounting, duplicate/uncertain replay and late cancellation publication.
Compare real two-message integration with the fixed adapter using one declared prompt/settings and
one isolated root; never infer native tools or scientific quality from it. Verify installed sources
for exact dependency versions and repeat only when a new change/failure justifies a rerun.

## Complexity Tracking

No exception or extra application is proposed. A transport guard and server-owned tool admission
are necessary because framework callbacks, checkpoints and high-level protocol calls do not by
themselves enforce the existing authoritative ledger. Custom worker graphs remain out of scope.

## Guide closure increment — 9 November 2026

Follow [guide-closure-design](../../docs/guide-closure-design.md). Add a narrow public CLI wrapper
around the existing frozen MCP server; retain the locked SDK2.3.0 and all private/direct/framework
contracts. Existing-root run dispatch and coordinated aliases delegate to existing native services.
No new schema/framework/dependency, scientific experiment or actual qualification is introduced.
