# Coordinate validation guide

Work in the isolated checkout with Python3.12/uv and existing locked dependencies; no model/source
acquisition. Read spec.md/plan.md/contracts before implementation. Source/state/proof preimages are
retained in ignored engineering archives. Main app stays on its working T114 proof until merge.

1. Run contract tests first; observe missing implementation before adding modules.
2. Run one controlled worker through the actual parent graph; then two/three under the same root.
3. Exercise all seven guide drills and inspect original ledger, private histories and source origins.
4. Crash after committed worker results; verify zero repeated completed searches/calls on resume.
5. Run local Ruff/format/mypy/pytest and installed artifact checks. Actual-model tests stay separate.
6. After the completed package is frozen, declare exact current qualification/activation actions
   before actual one-/two-worker checks. Preserve every outcome and stop unsuccessful dependent work.
7. Confirm CLI/API/UI mode availability only after genuine current evidence; keep Fixed default.

Human prediction/execution/explanation/mastery and research/held-out/release evidence remain
pending until actually supplied. No generated exercise answer is a human learning record.
