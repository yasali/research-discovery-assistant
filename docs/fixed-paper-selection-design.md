# Explicit paper selection for Fixed comparisons

The user approved continued correction after the T096 coverage diagnosis. Discover US2 already
requires comparisons of up to five selected papers; Investigate INV-001 preserves that baseline.
The existing request has no selection input, so mentioning an ID in prose cannot constrain its
top-five keyword route. This correction implements explicit user input, independent of any actual
trial paper or desired model response. No text parser interprets mentions, negation or source text
as routing authority.

## Contract

- Keep the original `ResearchRequest` unchanged. Add the opt-in `FixedPaperRequest` subtype with
  required `paper_ids`: an ordered tuple of one to five unique registered identifiers. Public task
  input accepts either strict shape. Omitting selection uses the original type, preserving default
  request/schema/prompt bytes and Single checkpoint schema identity. Reject empty explicit arrays
  and selection in Single rather than silently dropping a constraint.
- Validate identifiers structurally at the public boundary. In the reserved selection operation,
  resolve them against the request's frozen corpus, enforce the existing filters and verify stored
  source bytes. Preserve explicit order; reject unknown IDs and filter conflicts without filling
  remaining slots from search. No arbitrary URL, acquisition, model call or new permission follows.
- Use one original-ledger tool operation named `paper-selection`, then the unchanged bounded
  passage retrieval, packing, model, validation and publication stages. The default `paper-search`
  path remains unchanged. Selection, retries, cancellation and recovery retain the original root
  identity, spent/unknown usage, context and deadline. No automatic retry or new budget is added.
- Expose repeated `run --paper ID` arguments, the existing JSON task API, and accessible selection
  checkboxes on search results. Cap UI selection at five, clear it on a new search/corpus, and
  disable selection for Single or while a task runs. Saved reports do not create selection inputs.
- Frozen comparison/preparation builders reject nonempty `paper_ids`: their question/routing inputs
  cannot inherit this policy without a new explicit protocol. Do not modify T093/T096 declarations,
  operators, prior reports, failure criteria, source/model assets or unstarted arms.

## Compatibility and verification

The separate input type avoids leaking a Fixed-only field into Single's checkpoint schema. Test
exact old canonical bytes, strict JSON validation, ordering/duplicates/limits, unknown/wrong-corpus
IDs, filters, source failures, reserved-operation accounting, packet scope and recovery. Use only
synthetic IDs and controlled model responses for the correction. Test API/CLI/UI propagation and
frozen-protocol rejection. Old portable bundles must remain readable; changed-source recovery and
old frozen execution scopes must fail closed rather than being refreshed.

The public input union, task/Fixed-packet schemas and application source identity change; the
original request and Single checkpoint schemas remain unchanged. Archive the old application resources
and preserve original journals/assets. Existing native/scoped qualification becomes historical
and cannot qualify the new source automatically. No migration, dependency change, live acquisition,
actual-model trial, replacement attempt, public Single activation, comparison, human/source/scientific
acceptance, workflow, push or release is part of this correction. Fixed remains the default.

Run local Ruff/format/mypy, affected Python/UI checks, the full default regression suite and passive
historical/source/installed compatibility checks before the checkpoint commit. Actual model quality
and any later newly declared qualification remain separate.
