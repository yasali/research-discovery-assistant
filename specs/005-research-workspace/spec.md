# Feature Specification: Compact research workspace

**Feature Branch**: `codex/finish-guide`
**Created**: 2026-11-11
**Status**: Distinct theme, plain-language/cache revision and bounded qualification complete; see docs/evidence/ui/theme-actual.md
**Input**: Continue with UI changes, followed by explicit “then finish it” production integration.

## User Scenarios & Testing

### User Story 1 — Start a question without searching for controls (P1)

A local researcher sees the question, collection, mode and primary actions together. The reading
area explains the next step before results exist. Independent test: enter a question, change modes
and inspect the prepared action without running research.

Acceptance: at a1280×720 desktop size, question, mode and primary actions are visible without
scrolling. Fixed is initially selected. Choosing Coordinate reveals one/two-worker choices;
three workers are visibly unavailable rather than implied ready. Search and comparison remain
separate actions with plain explanations.

### User Story 2 — Adjust scope without crowding the question (P2)

Optional date/full-text filters open on demand and retain local edits when collapsed. Example
questions fill the question field only. Independent test: use an example, open filters, change the
date range and return to the question. Nothing is saved or executed implicitly.

### User Story 3 — Understand what is a preview (P1)

A researcher can distinguish an interactive layout preview from the working research app. A
persistent label and action confirmation explain that this preview does not run research or save
preferences. An explicit link opens the existing working application. No invented paper, finding,
usage, citation or completion state appears.

### Edge Cases

- Empty questions receive an inline explanation and focus returns to the question.
- An ending year before the starting year receives an inline error; no action proceeds.
- Small screens stack the controls and reading area without horizontal overflow.
- Long questions and titles wrap; keyboard focus remains visible and labels stay associated.
- Closing a disclosure does not erase unsaved fields; refresh resets the preview.

## Requirements

- **UI-001**: Display compact question, collection, mode and two distinct primary actions together.
- **UI-002**: Keep Fixed the default and explain the supported modes in ordinary language.
- **UI-003**: Reveal Coordinate worker selection only for that mode; permit1/2, visibly disable3.
- **UI-004**: Put optional date/full-text scope in an expandable group with a visible summary.
- **UI-005**: Example prompts only populate the question; no automatic search, inference or save.
- **UI-006**: Show an honest empty reading state with no fabricated research results.
- **UI-007**: Label every prepared action as a layout preview with no research/save operation.
- **UI-008**: Preserve the working app, its source-bound activation and existing data unchanged.
- **UI-009**: Provide labelled keyboard-accessible controls, visible focus and a small-screen layout.
- **UI-010**: Keep collection scope visible:50 papers,42 abstracts,5 stored full texts, development
  snapshot dated26 October2026; stored text is distinct from passages used.

## Success Criteria

- **SC-001**: At1280×720, question/mode/actions are visible without scrolling.
- **SC-002**: At390×844, no page-wide horizontal scrolling is required.
- **SC-003**: Example, mode, filter and prepared-action interactions are verified in the browser;
  neither preview actions nor invalid inputs submit research or save data.
- **SC-004**: The existing working app retains its original source identity and agent availability.
- **SC-005**: The delivered preview includes desktop/mobile visual verification and an explicit
  statement of its limits; no human usability or research-quality pass is inferred.

## Assumptions

Keep the current green/editorial visual direction unless the user supplies a preference. This
bounded checkpoint is a standalone layout preview alongside the qualified backend. Promoting a
chosen layout into the packaged app is a separate source-changing checkpoint, requiring renewed
qualification; this preview cannot reuse old evidence to authorize altered runtime code.

## Production integration — explicit11 November completion instruction

The user requested “then finish it” after being told the preview was not integrated. The remaining
scope is the working application, not another mockup. UI-011: integrate compact controls, examples
and expandable scope into the existing app, retaining every existing request/DOM/control boundary.
UI-012: real search, paper selection, evidence, run status/trace/export/cancel/recovery and personal
preferences/feedback/retention remain available. UI-013: source-derived counts and mode availability
come from the current APIs, never preview constants. UI-014: changing packaged assets invalidates
old actual proofs; collect fresh once-only declared Single then Coordinate1/2 evidence with unchanged
criteria/model/corpus/budgets before activation. Preserve historical proofs/failures and main assets.
UI-015: examples only fill the question; filters retain their exact existing submission semantics.
Production acceptance: actual desktop/mobile browser searches and evidence inspection succeed;
existing UI/API tests pass, fresh actual qualification activates only proven counts, and the final
8003 app contains the integrated layout with no preview-only action interception. Human/scientific/
held-out/fair-comparison/release acceptance remains separate. No new provider/model or acquisition.

## Distinct theme and plain-language revision — user instruction11 November2026

The user rejected the reused green/editorial appearance, supplied screenshots with oversized SVG
and unstyled suggestions, and asked for an easy-to-understand interface. Replace the visual system
with a distinct blue/white sans-serif research workspace. UI-016: question→find papers→compare
evidence is visible in plain language; hide optional details behind disclosures. UI-017: coherent
styles cover initial, results, evidence and report/personal screens on desktop/mobile, with clear
source levels and gaps. UI-018: each packaged stylesheet/script URL carries its own current content
identity so a new template cannot reuse an older browser-cached asset. Every inline icon has bounded
intrinsic dimensions, including without CSS. UI-019: keep exact native mode/request values and
all original controls; make choices understandable through friendly labels and short descriptions.
Preserve historical evidence and requalify the final package under unchanged actual gates.
