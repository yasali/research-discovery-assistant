# Implementation Plan: Coordinate

Active feature003, branch codex/finish-guide, isolated checkout; 2026-11-09. Complete guide §10
under the completion instruction. Main preview retains the verified T114 Single runtime during
work. Research/learning/release gates remain separate.

## Technical Context

Python3.12.14/uv0.12.5; existing pinned FastAPI/Pydantic/SQLite/HTTPX, LangChain1.4.7/core1.7.0,
LangGraph1.2.18/checkpoint4.3.1. T001 initially promoted LangGraph to a direct dependency.
The later [lock-restoration decision](../../docs/lock-restoration-design.md) supersedes that
metadata choice: retain the original exact lock and LangChain's transitive LangGraph dependency,
with all resolved versions/sources unchanged. Same local model/assets/pilot, no source acquisition.

## Constitution Check

I: claims retain producing source context and levels; deterministic join adds no scientific claim.
II: registered frozen sources only; source text cannot grant authority.
III: one real root/ledger/deadline, atomic reserves, observed/unknown charges and cancellation.
IV: task state remains separate from later explicit user preferences/feedback.
V: actual T113/T114 Single engineering acceptance precedes Coordinate; spec/plan/tasks/analysis
precede implementation; controlled tests never supply actual quality or learner mastery.
No exception or principle change is selected.

## Architecture

New modules: coordinate_contracts.py (submission/assignment/snapshot/packet/checkpoint/bundle),
coordinate_state.py (immutable CAS + serialized root pointer), coordinate.py (actual StateGraph,
worker adapter, deterministic join), coordinate_api.py/coordinate_readiness.py (new versioned
routing and qualification). Narrow optional _Session seams in investigate.py/agent_state.py and a
separate delegated verifier in agent_evidence.py retain default behavior. TaskRecord's support
property adds only the (single,coordinate-v1) pair; its field schema remains unchanged.

The graph is host plan → bounded Send workers → independent packet validation → deterministic
join → publication. Live services/ledger/locks are runtime context, not serialized graph history.
No LangGraph cache/store/opaque checkpoint is authoritative. Worker snapshots stay private; only
explicit authenticated packets reach the parent. Existing root lease and Store transactions govern
CAS commits, final publication and source ownership.

Workers use unchanged Single512/forced2048 model/native schema. Derived requests add explicit role,
subquestion and exclusions; original root identity is immutable. One shared model-turn lock covers
planning through reconciliation, while tools can run concurrently. Root global remaining and local
model/tool action caps govern admission. Typed local failure allows siblings; true parent cancel
stops all scheduling. Parent aggregation has zero extra model calls.

## Structure and phases

1. Scope/contracts/dependency identity and legacy-schema compatibility tests.
2. Worker-local state, delegated trace/history, root CAS and recovery tests.
3. Optional Single-session worker seam and shared-ledger admission, preserving old Single tests.
4. Actual LangGraph driver, immutable reducers, partial/overlap/source-safe host synthesis.
5. Dedicated CLI/API/UI status/recovery/export and passive availability, Fixed default.
6. Installed packaging/full local verification, separate prospective actual1/2-worker checks and
   data-only activation only on genuine current proofs. Preserve all failed/unknown history.

## Verification

Test before implementation: all seven guide drills, fabricated/swap/omission/conflicting-source
rejection, last-unit races, parent/local cancellation, deadline, unknown usage, worker history
isolation, CAS conflict/orphan, completed-worker recovery without IO, owned routing and legacy
schema/wire compatibility. Run Ruff/format/mypy/pytest; live checks separately declared/marked.
Inspect a graph diagram as planned until implementation verifies it; no fixture superiority claims.

## Alternatives

Rejected child task roots/child budgets (break one-ledger authority), shared AgentState pointer
(lost histories), opaque framework checkpoints (unsafe replay), equal800-output workers (cannot
admit original2048 finish), parent LLM synthesis (unnecessary budget/policy), and modified legacy
record schemas (break historical fingerprints). Research details are in research.md.
