# Coordinate T001 contract foundation

Independent Coordinate submissions, deterministic assignments, plan, worker snapshots/evidence,
CAS checkpoint, provenance and portable bundle records are implemented. Public authority/limits
are host-owned; worker count1–3, original root/deadline, scoped operation names and source/claim
inventory boundaries are explicit. No new root or legacy request variant is fabricated.

All 23 new contracts plus Ruff/format/mypy pass. Eight legacy schema fingerprints remain
exact; all 72 pre-existing source files are byte-identical. The installed/locked LangGraph1.2.18
is now an explicit dependency. No package version/source changed across the 88-package inventory;
`uv lock --offline --check` passes. The initial offline-cache resolution failure is documented.
Guarded import/construction has no writes, DB opens, networking, subprocesses or inference.

Spec/plan/data/contracts/tasks and local research precede this code. Fourteen requirements map
to ten bounded tasks; no critical/constitutional exception was found. Temporary actual-LangGraph
and real-ledger fixture research proved join/recovery/cancellation/admission behavior without a
model or network; those prototypes are research, not the production runtime or qualification.

Work remains isolated in codex/finish-guide. Main app and T114 proof stay unchanged/available.
No actual model/source request, runtime worker dispatch, public Coordinate activation, comparison,
human/scientific/learning acceptance, workflow, push or release occurred.
[Exact checks/hashes](foundation.json).
