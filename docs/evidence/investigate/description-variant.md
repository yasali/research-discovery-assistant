# Isolated description variant — 31 October 2026

T028 implements the trusted description binding from T019's unchanged plan. It changes only the
`search_passages` description in a per-instance registry. Default tool definitions, five counting
wires, argument/result schemas, MCP behavior, prompts, copy policy, guards and limits remain intact.
No variant profile or description is installed into the active baseline.

`BoundDescriptionVariant.load(path, expected_sha256)` reads the explicit local plan and constructs
a strict public declaration. It binds the parent hash, exact old/new text, baseline/variant registry
hashes and derived profile hashes. The only supported leaf is `/2/function/description` for
`search_passages`. Extra schema/profile changes, numeric profile coercion, bad hashes, duplicate
JSON keys and changed parent bytes are rejected. The local file path stays outside public records.
Counting/admission rechecks the source and profile; constructors and reads do not provision storage.

Per-instance framework wrappers, counter/probe wires and guarded SDK dispatch use that same
description. Tools retain their original service, authority, schemas and normalized results.
Variant qualification uses
`qualifications/comparison-variants/<parent-hash>/<binding-hash>/`; there is no baseline fallback.
Counter/native writers and failure invalidation target the original captured namespace. A copied
receipt from another parent cannot qualify the new binding, even when its profile hash matches.
Default qualification paths and active receipts remain unchanged.

Native lineage verification first checks/restores exactly the declared description leaf, then
applies the existing frozen copy-policy delta check. It does not erase other schema, message or
option changes. Public CLI/API/settings have no variant override, and public single execution
remains disabled. Supporting a scoped protocol helper does not authorize calling it against a
real provider in this engineering checkpoint.

Root configuration binds the declaration identity. Variant model-call observations retain its safe
public record; SavedCall, portable trace/provenance and recovery verify consistent registry/profile/
parent identities. The session captures the original binding before dispatch, including its failure
invalidation scope. Host binding drift cannot publish a result or turn uncertain usage into another
scope's allowance. Empty checkpoints remain bound by their root/profile/configuration identities.

The checkpoint schema hash remains
`d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd`.
No top-level proposal/checkpoint schema or migration was introduced; the strict saved-call decoder
accepts the optional declaration without changing the existing checkpoint schema identity.

## Agent-run verification

- **22 new cases pass.** Twelve of the first thirteen cases failed before implementation; the
  existing checkpoint-schema test passed. Additional cases cover receipt isolation/writers,
  original-scope invalidation during uncertainty, cross-parent empty recovery, exact copy-policy
  composition, private-path exclusion, profile coercion and relabelled portable metadata. The
  guarded installed SDK runs both normal and forced-finish-only fixtures with the correct registry.
- A broad focused run passed 144 counting/native/runtime/recovery checks before the final three
  integrity cases were added. The final full suite passes **629 Python tests, one actual-model
  test deselected**. Ruff lint/format, strict mypy over 49 modules, JavaScript syntax and seven UI
  fixtures pass. Fixtures explicitly stub native/runtime acceptance where required; no mock result
  establishes actual model adequacy or human learning.
- Fixture-only counting writes its five successful synthetic receipts to an isolated test scope;
  native fixture receipts remain failed. Baseline counter/native active-file sentinels are untouched.
  These are test artifacts, not actual qualification refreshes.
- The rebuilt wheel matches source. Installed passive imports/help/doctor/assets/empty UI and
  explicit temporary migrations pass with network/process calls denied. The wheel verifies a new
  variant fixture bundle without loading current model assets or constructing a runtime. It also
  verifies the old six-object recovered fixture and historical actual single bundle with its one
  uncertain reservation and blocked readiness unchanged.
- All **450 pinned files/receipts** remain unchanged, including T019's definition, T027's controls,
  original profiles/policy and historical artifacts. Fifteen fixed bundles and 127 review-packet
  hashes verify. Default registry/counting-wire/checkpoint identities match the pre-change capture.

The actual T019 plan binding is verified passively: parent hash
`49620ee1c171afb1fd6dcae8c3c48c64291acb46d8f841461d9251da8317f389`, binding hash
`507c8645d0ed8f943fd10e356f85566f4a44d476c5fa3f0ec701dce993aea2e2`, derived variant profile
`e347ee33d0822610197e0be3ebd0cae4e0fae127d2e669d1f68e9a90574b2712`.
This loads a declaration, not a qualified counter or active variant.

Machine evidence is in [description-variant.json](description-variant.json). There were zero actual
provider requests, generations, qualification refreshes or source acquisitions. No dependency,
database migration, GitHub workflow, new browser/container check, remote CI, push or release occurred.
T029's guarded comparison executor is next. Actual provider/agent acceptance, source/cache readiness,
substantive human inputs, comparison execution and research/release gates remain open.
