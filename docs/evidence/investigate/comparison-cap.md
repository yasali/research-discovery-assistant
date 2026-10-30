# Shared comparison output cap — 30 October 2026

T027 implements the fixed side of T019's shared 512-token per-call control. Trusted code can
construct `FixedWorkflow(..., comparison_output_limit=512)`. Omitting it preserves the existing
4000-token fixed cap and exact default configuration-hash formula. Only integer 512 is accepted;
Settings, ResearchRequest, CLI and API inputs expose no override.

The cap adds a distinct root/checkpoint configuration binding. Packing uses the smaller of the
selected cap and remaining cumulative output capacity; the ledger reserves that exact wire limit.
Packet/provenance retain `num_predict`. Original limits, creation time and deadline remain unchanged;
the normal comparison root still permits 4000 cumulative output tokens.

A different cap cannot claim a queued root or resume its checkpoint. Recovery rejects a rehashed,
internally coherent checkpoint packet above the bound cap. Configuration is rechecked before
generation and publication. Drift before generation prevents the call; drift after the response
prevents publication while retaining reported usage. Passive saved reads require no cap selection.

## Agent-run verification

- All 18 new boundary cases and 58 focused fixed/recovery/control checks pass. Initially 17 cases
  failed before implementation; the public-input rejection case already passed. Tests cover default
  configuration identity, strict passive construction, 4000/512/remaining-256 wire limits, exact
  reservations/provenance, wrong-cap admission, compatible resume without repeated retrieval,
  oversized rehashed checkpoints and drift before/after generation. These use fixture HTTP only.
- The full Python suite passes **607 tests, one actual-model test deselected**. Ruff lint/format,
  strict mypy over 48 modules, JavaScript syntax and all seven UI fixtures pass.
- Source/wheel identities match. Installed passive imports/help/doctor/assets/empty UI, constructor
  and explicit temporary migration checks pass with network/process calls denied. The wheel verifies
  a fixture bundle with one model call, 512 output reserved, 20 reported and an unchanged 4000-token
  cumulative ceiling. Its checker uses the original resolved data path, which configuration hashes
  bind, rather than the `/tmp` alias.
- Installed public routing and the old actual single bundle remain readable without current runtime
  construction. Its original live journal retains two models, one tool, 12,432 input / 573 output
  tokens and one unresolved reservation; no uncertainty is released.
- All 443 pinned files/receipts are unchanged: the previous 440 plus T019's plan and two definition
  records. Fifteen historical fixed bundles and 127 review-packet hashes verify. Native outcomes,
  active receipts, lock, source/model assets and database schema remain intact.

The unchanged T019 parent plan hash is
`49620ee1c171afb1fd6dcae8c3c48c64291acb46d8f841461d9251da8317f389`.
Its code hash remains the definition reference; future execution needs a separate final manifest
and compatible qualification. Machine results are in [comparison-cap.json](comparison-cap.json).

No actual provider request, generation, qualification refresh, acquisition, migration or dependency
change occurred. No GitHub workflow, new browser check, container rebuild, remote CI, push or release
was performed. The owned app is restarted with this checkpoint; public fixed defaults are unchanged
and single execution remains disabled. T028's isolated variant and T029's guarded executor remain
before T020, alongside actual-agent/source/cache readiness and substantive human inputs. No
comparison outcome or learning completion is claimed.
