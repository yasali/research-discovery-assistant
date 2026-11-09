# Coordinate interfaces

- POST /api/coordinate/tasks accepts CoordinateSubmission, trusted server owner only. Availability
  and current proof checked before creating an original root/plan. No arbitrary limits/owner/scope.
- GET /api/coordinate/availability is passive. Fixed/Single /api/modes legacy response stays intact.
- GET /api/coordinate/tasks/{id}, /report, /trace, /provenance and /export are owner checked and passive.
- POST /api/coordinate/tasks/{id}/cancel and /resume act on the original root; no new deadline/budget.
- CLI coordinate create/status/cancel/resume/export uses the same service. Existing commands/readers
  remain unchanged; bundle reader dispatches on explicit schema.
- UI adds Coordinate and worker count1–3; displays per-role coverage, partial gaps, total resources
  and source origins. Ordinary source search remains Fixed-shaped; task dispatch is mode specific.
- Worker adapter receives an original root, trusted assignment and private checkpoint/ledger view.
  It reuses actual create_agent; model/tool authority and operation IDs remain host-owned.
- Parent graph receives only typed public state and live host runtime context. Reducer rejects
  conflicting same-worker objects. Completed verified slots bypass worker execution on restart.
- Deterministic aggregation accepts independently validated WorkerEvidence only, preserves whole
  source-bound model objects and exact-source citations, records origins/overlap and missing roles.
