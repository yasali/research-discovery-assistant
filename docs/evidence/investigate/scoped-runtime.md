# T080 scoped runtime and recovery — 3 November 2026

Implement runtime configuration, durable scope declarations and portable provenance from the
[bounded design](scoped-runtime-design.md). Scope remains a trusted explicit input; no user profile,
scope or owner field is added to requests. Public single mode and the separate baseline/comparison
barrier stay closed. Fixed remains default. No real qualification or model/source request occurs.

## Runtime identity

Scoped tasks use single-scoped-v1 in the existing workflow_version field. Single-v1 retains its
original interpretation and configuration bytes. A scoped version requires scope metadata, while a
legacy version rejects it. Removing all scope fields cannot silently select legacy verification.
This is a runtime contract version, not a new request mode or orchestration topology.

The runner seals its original scope independently of the counter. Scoped configuration combines a
base configuration hash with the exact scope hash; trusted settings/data paths are normalized for
scoped work. Unscoped hashing is unchanged. Both original and terminal recovery reject a different
scope or a replaced counter scope, even when profiles and counted wires are identical. Fixed native/
copy-plan and current scope/code/lock/settings checks still precede new dispatch.

## Durable state without checkpoint migration

The first checkpoint publication writes an immutable runs/<task-hash>/readiness.json declaration,
binding the original task/owner, scope and base configuration hash. The declaration and checkpoint
are published under the existing checkpoint transaction. Identical later saves reuse the same
declaration; a changed, corrupt, noncanonical, missing or symlinked declaration rejects recovery.
Partially published bytes are never reset to obtain a fresh task allowance.

SavedCall, InvestigationResult and InvestigationCheckpoint fields/defaults are unchanged. The
checkpoint schema hash remains d2a173b6…. Empty checkpoints bind scope through the original task's
version/configuration/root hash and immutable declaration, with no dummy call or new default field.
Original code, owner, limits, deadline, spent/unresolved usage, source membership and replay fences
remain authoritative. A current active scope cannot replace the task's original scope. No database
schema migration, generic object deserialization or automatic readiness refresh is introduced.

## Portable provenance and passive reads

The existing free host_runtime dictionary stores canonical scope body/hash and base configuration
hash beside the existing synthesis binding. The verifier recomputes the scope configuration and
matches recorded producing code/lock/model/profile identities. It does not require current code,
qualification, model assets, a data directory or a provider. Scope presence, hashes, base identity,
version and the existing checkpoint/root binding all validate; rehashing altered metadata does not
bypass those contracts.

Saved artifact routing recognizes the scoped runtime version without changing creation/execution
gates. Published history remains verifiable after the live declaration is removed, because portable
provenance carries its own binding. Valid scope metadata is not model-quality or semantic acceptance.

## Verification

Forty-two new cases cover strict task/provenance metadata, immutable/corrupt/missing/symlinked root
declarations, metadata stripping/downgrade, recorded versus current identity, configuration
normalization, unchanged legacy hashing, empty checkpoints, scope/counter rebinding, owner/limits/
deadline/code denial, restart without repeated reads, unknown charges and in-flight cancellation.
One terminal-recovery test exposes and then verifies a new explicit counter-versus-sealed-scope
check. A fresh focused run passes all 159 new and related legacy cases before source freeze.

The passive audit verifies 1,376 pinned files and eight exact source preimages. Original checkpoint/
call/result records match old syntax trees; task/provenance field defaults remain unchanged, with
only the allowed workflow-version values extended. Five actual historical bundles revalidate,
retaining T049's unresolved reservation/12,434 input, T066/T071 failures and T076's partial/unreviewed
one finding/two citations/three gaps. No old receipt, pointer or actual result is rewritten. Old
execution qualification remains code-stale; no live readiness is inferred from this software work.

Final frozen-source checks pass: 1,823 Python cases (one actual-model case deselected), seven UI
cases, Ruff/format (316 files) and extended mypy (61 files including six frozen harness/observer
scripts). CPython 3.12.14, uv 0.12.5 and the lock are unchanged. The idle local preview is refreshed
on loopback 8002; page/mode/owner checks pass with fixed default/single blocked and no task or model
creation. Results are recorded in the [machine evidence](scoped-runtime.json). Existing import/
help/doctor checks retain their read-only contract. Eight learning rows and fifteen comparison slots
retain their human/source gates. T081 is the next bounded guarded public-factory/activation task;
T082 retains installed distribution verification and preparation of a separately declared actual
qualification sequence. Neither sequence nor activation runs automatically here.
