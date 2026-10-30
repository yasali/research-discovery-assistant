# Local mode controls — 30 October 2026

T017 implements CLI/API/UI mode routing and passive inspection for saved single runs. Fixed remains
the default. **Public single execution is disabled** with `single_mode_not_ready` because the
recorded actual-agent/provider gate remains unresolved. There is no settings, environment or
request-field bypass. Enabling it requires a later evidence-backed acceptance change; fixture
success and fresh counter receipts cannot accept the failed actual assessments.

## Public behavior

`run --mode fixed|single` accepts explicit selection. `POST /api/tasks` uses the same strict
`ResearchRequest`; omitted mode remains fixed. Public single admission checks the acceptance gate
before constructing the model runtime, accessing assets or creating a task. The internal path then
requires compatible counting/native qualification and creates an owned `single-v1` root with the
original ceilings and complete execution context. Execute claims a queued root under its exclusive
lock before any dispatch. Single's existing ledger, middleware, transport and publication guards
still own every operation.

`GET /api/modes` reports the fixed default and disabled single mode without checking a provider or
provisioning storage. The UI shows both choices, a disabled single option with an explanation, and
the saved run's own mode. A failed availability read leaves single disabled. Search stays passive.
The observed browser accessibility state confirms the fixed default, disabled single option and
explanation with the existing frozen collection; no run was started.

Status, trace, Markdown and portable bundle reads route by the stored request/version. Completed
single traces expose the verified public agent record; interrupted roots expose journal diagnostics
without accepting checkpoint content as a report. These reads do not construct a current counter,
require current model assets or refresh qualification. A separate passive artifact reader shares
the existing strict bundle verification, hashes, original source checks and a 16 MiB bundle ceiling.
Current runtime export delegates to that reader. Fixed report behavior and historical bytes remain.

Cancellation commits the owned root before signalling its in-process job. Explicit resume selects
the saved mode, checks acceptance/code/checkpoint compatibility before scheduling and rechecks under
the execution lock. Verified terminal output can publish without another call. No fresh root,
deadline or budget is created. Foreign-owner inspection, export, cancellation and resume are denied.

## Agent-run verification

New interface tests first failed before implementation (eight Python cases and four UI cases).
Final verification passes **16 new Python cases, 35 targeted regressions and all 589 Python tests**
(one actual-model test deselected). Ruff lint/format, strict mypy over 48 source modules, JavaScript
syntax and all seven UI fixtures pass, including four new mode-control cases.
The fixtures explicitly stub acceptance and model qualification; their successful dispatch is not
real-model evidence. Subsequent checks cover blocked zero-provisioning admission, authority-field
rejection, passive reads with runtime loading forbidden, owner isolation, cancellation ordering,
compatible terminal resume, code-change rejection before scheduling, CLI dispatch and unknown
fixed-version diagnostics.

The original fixed-only API rejection test now explicitly injects the fixed-only workflow, retaining
its original 503/error assertions. The new public router separately returns a 409 readiness error
without creating a root. This preserves the fixed boundary while testing the new admission policy.

Installed-wheel checks verify source/package identity, passive imports/help/doctor/empty UI/assets,
explicit temporary migrations and blocked admission without provisioning. With network/process
calls and current runtime construction forbidden, the public router verifies the historical single
report, agent trace, provenance and bundle. Its original live journal still retains 12,432 input /
573 output tokens, two model calls, one tool and one unresolved reservation; the uncertain call's
8,572 input / 512 output reservation is unchanged.

All 440 pinned prior files/active receipts remain intact. Fifteen historical fixed bundles and 127
review-packet hashes verify; original native outcomes remain 5/10, 9/10 and 10/10. The lock and active
database schema remain unchanged. There was no actual provider request, generation, qualification
refresh, acquisition, new dependency, migration of the original database or GitHub workflow.
Container rebuild, remote CI, push and release were not performed. Software/browser observations
do not establish scientific/source acceptance or human learning.

Final counts and identities are recorded in [controls.json](controls.json). T019/T020 comparison work
still requires reviewed source/task inputs and actual-agent readiness. The historical HTTP 500
cause remains undetermined; scientific/source, human and release gates stay open.
