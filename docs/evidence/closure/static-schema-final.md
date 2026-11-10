# Final native-binding and static-schema software checkpoint

10 November 2026. Source0212db0f7081c3605b3f88db1308c3986dadc3b67498f8c716aed5b56986bb27;
lock9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7.
[Design](../../static-schema-efficiency-design.md), [exact measurements](static-schema-final.json).

The native-binding correction is retained. Pure fixed tool/finish schemas now reuse at most three
immutable JSON definitions, returning fresh decoded views; description variants remain uncached.
The existing framework converters construct the definitions lazily. Schema/registry/wire content
and native fingerprints remain unchanged. No qualification result, token count, source/model data,
prompt, preference or authority is cached. Every original qualification, asset/source, identity,
scope, journal, reservation and deadline check still runs. Runtime schema mutations still reject
before dispatch. Before implementation the construction tests failed2/passed4;187 targeted cases
passed after implementation, including the real framework mutation-rejection cases.

Current default coverage is2930 passing cases across disjoint source-identical segments, not one
clean invocation. The first exhaustive four-file-batch run recorded2928 passes and two failures:
a test assumed the checkout lock must differ from the historical lock, and a process race test
included interpreter/import startup in its admission-lock handshake. Both original failures/logs
remain preserved. The lock test now supplies an explicitly different test hash while retaining its
original rejection assertion and frozen historical data. The process helper arms its child before
admission; startup has its own30-second bound, with unchanged10-second mutation/deadlock bounds,
blocked-mutation assertion, immutable-root checks and production storage code.

All68 cases in those two corrected files passed. Coverage auditing excludes their entire earlier
results, substitutes the complete corrected-file results, verifies every retained file's original
hash, source/lock identity, disjoint case inventory and total2930 with zero skipped/failed current
cases. Only an existing datetime.now-derived future node label is normalized for inventory
comparison; test inputs/expectations are not normalized. Every initial outcome is retained.

The rebuilt installed wheel passed187 schema/runtime checks plus68 corrected-file cases (255
distinct cases). An initial installed collection missed a test-helper import path; the corrected
tests-only path was added without src, and actual installed origin/identity was independently
verified. Passive imports/help/doctor/app/missing-store/mode reads observed zero forbidden events
and no data-directory creation. All28 Node UI cases, Ruff, format(540 files) and mypy(85 sources)
pass. Native/model/source/human acceptance is not inferred from these software checks.

Prior actual Single success and all stopped scopes remain historically intact. This changed
source correctly closes their current activation. A fresh exact unchanged-recipe declaration in
configs/guide-final-current-single-run.json is committed before generation; the tested operator,
profiles, recipe, corpus, model, limits and first-unsuccessful-stop criteria remain unchanged.
Only genuine current success permits data-only Single publication and a separate current
one-/two-worker Coordinate declaration. No prior failed worker/root is replayed or promoted.
