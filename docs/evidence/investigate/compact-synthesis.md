# T042 compact synthesis software checkpoint — 1 November 2026

**An opt-in compact-emission candidate is implemented and verified offline. No actual candidate
acceptance is claimed.** `InvestigationRunner` and the explicit development check accept only
`baseline` (default) or `compact-v1`. The latter appends one fixed suffix only during forced final
synthesis. It requests concise supported output, necessary gaps and omission of empty optional
fields under the existing 512-token cap. It supplies no research answer or semantic test hint.

Baseline SYSTEM/FINAL bytes and configuration hashing remain unchanged. Compact binds its name
and exact instruction hash into the root configuration. Read-only selection properties prevent
free-form setter use; changed selection/instruction rejects wrong-root/checkpoint reuse before
dispatch. Counted wire, SDK serialization and trace agree. All history/evidence, registry/final
schema, model parameters, root limits and publication/usage guards remain authoritative.
The explicit check result identifies the candidate and states that acceptance scope excludes
the baseline and frozen comparison. No CLI/API/UI selection or public-single activation was added.

All 91 focused cases and **779 Python tests** pass, with one actual-model test deselected. Fourteen
new cases cover strict selection, unchanged first request/final history/schema/cap, configuration
and recovery isolation, default omission, publication/cancellation and uncertain failure without
retry. Seven UI fixtures, Ruff lint/format and mypy (51 files including the diagnostic helper) pass.
The initial targeted run finished after implementation began and passed eight cases; no pre-change
red result is claimed. Subsequent focused and full runs completed against stable package bytes.

Two packaging invocations failed because no-build-isolation lacked setuptools and the isolated
check cache lacked its pinned backend. The offline build using the existing default cache passed
with setuptools 84.2.0; no dependency/lock upgrade occurred. The installed wheel matches source
identity, keeps checkpoint schema d2a173b6… unchanged and passes passive doctor/import/UI and
explicit temporary migration checks. With network/processes denied it verifies the prior T039
actual bundle and unknown usage, safe error shielding, candidate identity and frozen protocol.

All 502 pinned prior artifacts, current receipt bytes, original failures and the immutable T019
parent remain intact. Package code changed, so code-bound readiness must be freshly qualified
before actual use; this task did not edit or refresh receipts. Zero provider requests, generation,
source acquisition, workflow, comparison, push or release occurred. T030, T031/T020 and human/
scientific/source/release gates remain open. Any next actual candidate trial requires its own
bounded declaration and original nine criteria; a candidate pass cannot accept the baseline.
