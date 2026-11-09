# Coordinate records and state

- CoordinateSubmission: schema/mode, question/corpus/filter values, worker_count integer1–3.
  It is independent of legacy ResearchRequest/ResearchInput schemas.
- CoordinatePlan: original parent task/request/configuration/corpus/code/lock hashes, submission,
  ordered1–3 assignments and native supported-recipe identity. It is immutable before dispatch.
- WorkerAssignment: stable ID/role, derived Single request/subquestion, exclusions/source scope,
  parent hashes and action caps. These are allocations under the parent, never new deadlines/roots.
- WorkerSnapshot: assignment/root bindings, existing public InvestigationResult/history and exact
  namespaced operation inventory. Private to one worker, immutable CAS bytes.
- WorkerEvidence: typed partial/completed/failed/cancelled/budget/unstarted outcome, snapshot/final
  source refs, source-validated claims/citations/gaps, explicit host failure_code and own reported/reserved usage. No passed flag
  substitutes for independent verification.
- CoordinateCheckpoint: original root/plan/reservation hashes, phase and ordered worker slot refs.
  One serialized writer commits expected-pointer CAS; completed means its pointer commit succeeded.
- CoordinateProvenance/Bundle: parent report, plan, worker packet/snapshot refs, global totals,
  origin map, source overlap/action repetition and source corpus; separate schema/bounds/readers.
- CoordinateQualification/Activation: exact code/lock/settings/recipe/model/source/declaration and
  actual graph result/journal refs. Fixture provenance cannot grant public mode.

Root transitions retain queued→running→partial/completed/failed/cancelled and original deadline.
Worker unstarted→running→completed/partial/failed/cancelled; recovery can continue only verified
history, bypasses completed slots, and blocks reserved/uncertain unmatched dispatch. CAS conflicts
or source/code changes fail closed. No migration to old task/ledger tables is required.
