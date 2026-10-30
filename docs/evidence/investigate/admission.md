# Cancellation and admission checks — 30 October 2026

T016 verifies in-flight cancellation, late output, competing admissions and retry boundaries using
offline fixtures. It fixes one shared-ledger gap: an explicit retry now requires a **settled,
non-overrun** parent with a retryable outcome. Unknown consumption remains charged and cannot
authorize a resend. The existing single-runtime cancellation and publication guards passed without
changes to `investigate.py`.

## Observed behavior

- Cancellation is persisted on the owned root before signalling its asyncio job. Cooperative
  cancellation during an admitted chat leaves uncertain usage reserved. A cancellation-resistant
  response retains its reported 100 input / 20 output tokens, but its finish is not accepted into
  a checkpoint or report. Neither case schedules another operation.
- Cancellation immediately after model admission prevents even identity lookup or chat I/O.
  The admitted model attempt remains counted with known zero token consumption.
- A tool thread that ignores stopping cannot publish its late payload. Cancellation produces no
  report; a tool timeout produces a claim-free partial with `tool_timeout`. After the thread is
  released, the saved task, ledger and model-dispatch count remain unchanged. The shorter 0.5-second
  timeout is fixture configuration only.
- A competing execute or resume is refused with `task_busy` while the original root is running,
  without extra usage. Eight independent SQLite connections competing for the last model, tool,
  input or output allowance admit exactly one operation. Cancellation/admission events have one
  atomic journal order; an already cancelled root admits none.
- For model and tool retries, eight contenders admit exactly one explicitly eligible child and
  charge it to the same root. A second child, grandchild, disallowed outcome, zero retry allowance
  or exhausted root cannot add spend. Reserved, uncertain and partially known model calls cannot
  authorize a retry. Two of these uncertainty checks failed before the ledger fix.
- The current single runtime has **zero automatic retries or schema repairs**, including when the
  generic root retry allowance is one. Fixture HTTP 503 and malformed finish decisions each cause
  one model dispatch, retain their failure and stop. Caller-supplied tool retry authority is denied
  before admission.

## Agent-run verification

The focused suite passes **63 checks**, including **31 new cases** (19 ledger and 12 runtime cases).
The initial run had two failures, both caused by uncertain retry parents; after the fix all pass.
Mocks exercise the installed agent framework but stub model qualification explicitly. They do not
qualify a real model, establish source support or supply human learning evidence.

The full Python suite passes **573 tests, with one actual-model test deselected**. Ruff lint/format,
strict mypy over 46 source modules, JavaScript syntax and all three existing UI fixture checks pass.

Installed-wheel checks pass for passive imports/help/state construction, missing-qualification
denial, doctor, empty UI/assets and an explicitly created temporary database. Source and installed
package fingerprints match. Network/process-denied passive export verifies both the existing
six-object recovered fixture bundle and the historical failed actual bundle. The historical live
journal still matches its saved bundle: two model calls, one tool, 12,432 input / 573 output tokens,
and one unresolved reservation containing 8,572 reserved input / 512 reserved output tokens.

All **440 pinned prior files and active qualification receipts** are unchanged. Fifteen historical
fixed bundles and 127 review-packet hashes verify; original 5/10, 9/10 and 10/10 native results are
preserved. The lock is unchanged. There is no migration, dependency change, GitHub workflow,
actual provider request, model generation, qualification refresh or source acquisition.

Machine-readable results and full-suite verification are recorded in [admission.json](admission.json).
The existing schema remains `0002_reservations`; imports and doctor remain read-only. Browser and
container checks, remote CI, push and release were not performed at this checkpoint.

T017 public controls are next. The historical HTTP 500 cause remains undetermined and actual-agent
readiness remains blocked. Scientific/source review, human learning and release gates stay open.
