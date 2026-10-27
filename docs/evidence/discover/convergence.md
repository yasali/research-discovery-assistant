# Discover convergence — 27 October 2026

The Spec Kit convergence pass assessed the active specification, plan and task list against the
implementation: fifteen functional requirements, six success criteria, ten story acceptance
scenarios, nine design choices and five constitutional principles. It appended T026–T028 to the
existing task list without changing the specification, acceptance thresholds or reviewer checklists.
This is an engineering assessment, not independent semantic/source review.

Three HIGH partial findings were recorded:

| Finding | Resolution | Evidence / remaining work |
| --- | --- | --- |
| DSC-012 / US3 AC1: roots without a published report lacked inspectable creation-time provenance | T026 implemented | Every newly created workflow root captures its request/configuration/code/lock/corpus/expected-model context and trace ID. Owned CLI/API trace reads return safe diagnostics for queued, cancelled and failed roots. Observed model identity is journaled before generation; cancellation preserves observations/usage without publishing late findings. Legacy roots explicitly report missing historical context. |
| DSC-012 / DSC-014: evaluation task/split identities lived outside the portable run | T027 implemented | Host-owned evaluation ID, development task ID, repetition, dev split, canonical taskset hash, original task-file hash and review basis are bound into immutable roots and report provenance. Bundles reject context mismatches. Public task JSON cannot supply this context. |
| DSC-001 / DSC-014 / DSC-015 / Constitution V: real task/source/claim review and scientific acceptance remain unperformed | T028 open | T013 and T023 remain unchecked. Blanket document approval and software fixtures cannot supply human judgements. The 50/5 pilot is retained; no held-out material was inspected and no expansion or later framework was added. |

Verification after T026/T027: **184 tests passed, one actual-model test deselected**; locked Ruff,
format, strict mypy, JavaScript syntax and diff whitespace checks passed. Focused cases cover queued
cancellation with no run directory, CLI/API trace inspection without a report, in-call cancellation
with observed identity but no late claims, failed artifact persistence, unchanged usage/dispatch
permissions after model observation, host-context request rejection and tampered evaluation bundles.
The rebuilt installed wheel and network-disabled/read-only container also passed the packaged
doctor/UI/profile/lock/migration smoke with zero provider calls; see [reproduction](reproduction.md).

Diagnostics contain safe stage/error/identity/accounting metadata, not response text or packet
findings. They explicitly do not recheck original sources or certify claims. Published manifests
retain their original stored bytes; historical missing context is not fabricated. Trace controls
passed in-process API and JavaScript checks. Fresh partial/cancelled trace and bundle controls were
subsequently checked in the browser; see [browser verification](browser-verification.md).

T025's convergence and gate-recording work is complete. Discover scientific acceptance is **open**,
not passed. See [acceptance](acceptance.md) and the [feature register](../../feature-register.md).
