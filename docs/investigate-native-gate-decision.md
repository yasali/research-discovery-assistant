# Decision needed after the native capability baseline — 29 October 2026

The frozen first batch completed all ten prompts: five passed, five failed. The model emitted the
expected function names and native call groups, but six lookup arguments shortened
`paper:capability-1/2` or `passage:capability-1` to `capability-1/2`. The host denied those unregistered
IDs. No alias, rewritten identifier, changed expectation or fallback converted the failures into
passes. See [all actual outcomes](evidence/investigate/capability.md).

INV-005 requires a separately documented decision when native adequacy fails; T010 explicitly stops
before orchestration. The current model supports native function calling mechanically, but this
baseline does not establish adequate registered-ID preservation. T011–T017 remain gated.

## Approved next bounded task

Keep the existing model/digest, tools, source snapshots, exact ten user prompts/expectations,
temperature/seed and per-task ceilings. Preserve this failed baseline. Run one separately declared
experiment changing only the trusted system instruction by appending:

> Copy identifiers exactly as supplied, including every prefix and colon. For example, the ID
> `paper:capability-1` must remain `paper:capability-1`, and `passage:capability-1` must remain
> `passage:capability-1`. Never shorten an ID to `capability-1`.

Before execution, version the experimental plan and write tests proving the delta is only this
instruction. Reuse the baseline's ten frozen public fixtures and normalized seeded results with new
isolated task journals; preserve corpus/source identities. Keep native calls, strict registry checks
and the original 10/10 pass requirement. Refresh counter qualification only if code identity changes,
then run the ten experimental tasks once, without repair/retry or a prompt search. Report every
outcome and aggregate consumption separately from the baseline.

If the experiment passes all ten, retain and freeze that explicitly approved instruction for the
later runtime rather than requesting another routine approval. A failed experiment leaves the gate
closed and requires another documented decision. The approved experiment is now implemented and executed once; it is not a model switch or a
completed human one-variable learning exercise.

The user explicitly approved this experiment on **29 October 2026** with “approve and continue”.
Implementation is T023; the [actual experiment](evidence/investigate/id-copy-experiment.md) completed at 9/10. Approval changes no historical
expectation or human learning field. The model, frozen baseline and required 10/10 criterion remain.

All prefixes were preserved, but one query was copied incorrectly. The 10/10 gate is still closed;
the [separate next decision](investigate-query-copy-decision.md) is prepared and unexecuted.
