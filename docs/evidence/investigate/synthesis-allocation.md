# T044 final synthesis allocation software checkpoint — 1 November 2026

**The isolated `synthesis-1024-v1` candidate is implemented and verified offline. Actual acceptance
is unstarted.** Research calls stay at 512; forced synthesis receives 1,024 from the unchanged
4,000-token root. The original baseline final instruction, question, schema, source evidence,
model/settings and original nine criteria are retained. Baseline and compact-v1 remain at 512,
with unchanged configuration formulae; the frozen T019 protocol/parent is unchanged.

Selection, instruction hash and both allocations bind to the root configuration and explicit
check result. Research admission keeps 512+1,024 output available; insufficient final capacity
stops without dispatch or fallback. The selected allocation agrees across counted/SDK/forwarded
wire, context check, durable reservation, unknown charge and overrun handling. The counter keeps
its default 512 boundary and requires explicit permission plus the exact finish-only shape for
1,024. Input profile/guards are unchanged; output allocation alone preserves the rendered frame,
while changed wire bytes are counted normally. No exact/universal counting claim is made.

Thirteen new pre-change cases initially failed. The first implementation run passed twelve and
exposed an overrun-test expectation mistake: existing durable reconciliation correctly reports
`usage_overrun`, retains 1,025 output tokens and fails the root. That behavior is now explicitly
asserted. Broader checks passed 127 cases. The first full run passed 797 with one legacy counter
callback failure. The implementation preserved the old single-argument callback on 512 policies;
all 46 affected checks then passed. Final verification passes **798 Python tests** (one actual-model
test deselected), seven UI fixtures, Ruff lint/format and mypy (51 files including the observer).
Nineteen new cases cover allocation, capacity, unknown/overrun usage, SDK mutation, identity,
recovery, strict counter permissions and explicit driver metadata. No old release assertion was
weakened or prior outcome rewritten.

The final offline-built wheel matches source identity and passes passive import/doctor/empty-UI,
explicit temporary migration, old-bundle/unknown-usage verification, candidate/counter permission
and unchanged input-frame checks. Baseline/compact identities and checkpoint schema d2a173b6…
remain compatible. The first and final build artifacts/logs are separate, retaining the pre-fix
software result. Locked dependencies/model/tokenizer/source assets remain unchanged.

All 520 pinned existing artifacts/current receipts remain intact, including T043's failed trial,
archived active bytes, numeric log metadata and unchanged uncertain usage. Zero actual provider
request, generation, qualification write or source acquisition occurred in T044. Current code-bound
readiness is stale until explicitly qualified; no receipt was edited to grant readiness. No public
mode, frozen comparison, human/scientific/source gate, workflow, push or release was changed. Any
actual allocation trial requires a separate bounded declaration; it cannot accept the old baseline.
