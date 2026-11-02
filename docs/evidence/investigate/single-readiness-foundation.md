# T078 passive single-readiness foundation — 2 November 2026

Implemented only the first contract from the [T077 decision](../../investigate-required-gaps-readiness-decision.md):
`single_readiness.py` adds fixed recipe data, strict declared scope identities, independent path and
portable metadata helpers, current identity checking and original-or-stricter public root ceilings.
These helpers are not wired into a counter, qualifier, runtime or public factory. Fixed remains the
default; public single and the separate frozen comparison barrier remain closed. No qualification,
activation, model/provider operation, asset acquisition or new dependency is introduced.

## Contract

`public_single_recipe()` constructs a separately validated copy of the frozen T077 recipe without
reading model/source/receipt files. Its canonical SHA remains f0933cd6… and binding/profile remain
ccc35ac8… / ad3f1a0d…. Other valid finish bindings, allocation/model/corpus/plan mutations and
non-integer allocations reject. The recipe is fixed data, not a user configuration surface.

`SingleReadinessScope` requires all seven declared fields, including an explicit 32-lowercase-hex
attempt. It generates no nonce, code identity or implicit defaults. The frozen historical synthetic
input still reproduces ebca3914…; a changed attempt or producing code gives a separate identity.
Current freshness checks code, lock and normalized trusted settings, and rejects a settings/model
tag or digest inconsistent with the fixed recipe. Path resolution creates no directory. Old scopes
remain parseable but are code-stale for execution after this source addition.

`scoped_readiness_root()` preserves the exact legacy root when scope is absent. For a declared scope
it requires the fixed binding and a matching synthesis-finish-variants/<binding> root, then adds
readiness-epochs/<scope>. It neither inspects occupancy nor creates a directory. Cross-pair/copy
mutations reject. Scope-aware writers and exclusive-attempt behavior remain T079 work.

`readiness_result()` / `readiness_runtime()` return `{}` for no scope. Present metadata uses only
new free dictionary entries single_readiness_scope and single_readiness_scope_hash; runtime stores
canonical JSON. Readers require both fields, exact identity and the fixed existing synthesis binding.
Partial/null/corrupt/changed-attempt/cross-pair records reject. Runtime JSON must be canonical.
`require_scope_match()` checks exact presence and identity, so a scoped caller cannot fall back to
legacy absence. Historical readers do not check current code/qualification or load model assets.
No existing typed profile, receipt, result or checkpoint field is added or changed.

`require_public_root_limits()` compares validated limits with the pinned recipe's original ceiling,
permitting stricter limits without narrowing the shared RootLimits type used by older probe roots.
Validation occurs before serialization: invalid copied booleans cannot serialize into valid integer
allowances. Copied records are revalidated at helper boundaries.

## Verification

The focused contracts first fail for the missing module. Subsequent checks expose and correct copied
budget boolean normalization and the fixed-recipe/model-settings mismatch. All 132 focused cases
then pass. A fresh-process audit hook denies file writes, directory creation, database connections,
network connections and subprocesses across import, helper construction, help and doctor. Doctor
leaves the model not_checked and the empty working/data directories untouched.

The passive compatibility audit verifies all 1,344 pinned prior files and five real historical
portable bundles: T043, T049, T066, T071 and T076. T049 retains one unresolved reservation and
12,434 input tokens. T066/T071 retain their original failures; T076 retains its partial/unreviewed
one-finding/two-citation/three-gap report. No receipt is refreshed or relabelled. The checkpoint
schema remains d2a173b6… and lock remains 9a3b277e…. Adding the source module deliberately changes
the application code identity; T076 receipts are historical and not current-code readiness.

Final frozen-source checks pass: 1,741 Python cases (one actual-model case deselected), seven UI
cases, Ruff, formatting (307 files) and mypy (59 files, including six frozen harness/observer scripts).
CPython 3.12.14 and uv 0.12.5 are unchanged. The idle task-owned preview is restarted on loopback
8002 at current code; page/modes reads pass and the diagnostic owner remains isolated. No task
creation or model call is performed. The initial sandbox loopback client was denied before HTTP;
the same passive checks then pass with local listener permission.

Full regression results are recorded in the [machine evidence](single-readiness-foundation.json).
An earlier full run overlapped source editing and was interrupted after cached-code admission
failures; it is not counted as a pass. A fresh affected API run passes 16/16. The final full run
uses frozen source. Software fixtures/audits remain distinct from model-quality, semantic/source
review and human learning evidence. Eight learning rows remain Pending and fifteen comparison
slots remain not_started. T079 is the next bounded integration task; T080–T082 remain open.
