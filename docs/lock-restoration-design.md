# Restore the qualified dependency graph

9 November 2026. The user requested completion of the backend before UI changes.
The first bounded checkpoint is dependency metadata restoration, verified without inference.

The stopped scope817e731a5103e44bfdaf66b437abfb7ca2b1336f08e8a47aa36a19fb7fe84ee2
remains consumed and failed; its passed counter and unstarted downstream cases are immutable.
No baseline, recipe, source, model, validator, expectation or historical receipt is changed.

Coordinate T001 added one direct LangGraph dependency declaration. Its lock delta consists only
of two references in the root project's dependency metadata. Every resolved package record,
version, source, artifact and transitive dependency is identical to the pre-existing lock.
LangChain1.4.7 already requires LangGraph and the committed lock selects LangGraph1.2.18.

Restore pyproject.toml and uv.lock byte-for-byte to the original main checkpoint a9fb493.
This reverses the optional direct-declaration part of T001, not the Coordinate implementation.
Continue to use uv with the committed lock; a future dependency change requires a separate
qualification decision. A transitive dependency is an intentional packaging tradeoff here.
Verify offline locked resolution, complete resolved-record equality, installed framework
versions, unchanged package source identity, focused qualification/runtime checks and rebuilt
wheel provenance/passivity. Preserve earlier full-suite evidence under its original lock identity;
do not relabel those 2917 cases as having run against the restored lock.

The exact-lock baseline check stays unchanged and must pass through actual equality. Existing
main activation is never copied to this checkout. After verification and a checkpoint commit,
declare a fresh once-only current Single sequence against the restored lock and original recipe,
with the existing unmodified operator, original ceilings and first-unsuccessful-stop behavior.
This is a separately designed lock-restoration qualification, not a resume of the consumed scope.
Audit original journals independently before any data-only activation. Only genuine current
Single success permits the separately declared one-/two-worker Coordinate sequence. Stop at
the first unsuccessful dependent case; record all later cases as unstarted, without retries or
replacement. No acquisition, model startup, provider change, workflow, push or release.

Consistency review: COO-013/014 still require genuine current source/lock/model evidence;
COO-002 still uses actual locked LangGraph; native public schemas/recipes and all constitutional
principles stay unchanged. T001's historical completion remains recorded with this superseding
dependency decision. T008/T009 remain open until actual evidence meets their original criteria.

## Explicit service-start authorization

9 November 2026: after the connection-refused result was recorded in757124a, the user answered
"sure" to starting the existing local Ollama service and continuing a newly declared qualification.
This authorizes that service startup and one subsequent unchanged-recipe sequence, followed only
on genuine success by current Single data publication and the already planned bounded Coordinate
checks. It does not authorize downloads, new model/provider choices, modified criteria, retries,
larger budgets, a resume of either consumed scope, workflow, push or release.

Start the installed binary on its loopback listener; preflight only version and installed-model
metadata. Require runtime0.40.11 and the original qwen3:4b-instruct-2507-q4_K_M digest0edcdef3….
No generation warmup. Before generation, commit a fresh exact scope/database preimage using the
unchanged tested operator and original caps; current source/lock/profile/recipe stay frozen.
Stop the first unsuccessful gate, independently audit original owned ledgers and preserve all
prior failed/unstarted outcomes. Service startup is the sole operational scope amendment.
