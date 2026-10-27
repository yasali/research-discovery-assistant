# Conservative abstract labels — 27 October 2026

T035 corrects an acquisition-origin/content-label mismatch found during the offline rejection
diagnosis in [T034](claim-review-results.md). A BioC paragraph with an explicit `ABSTRACT` locator
can originate inside a `full_text` source. A model may conservatively label a claim citing that
paragraph `abstract`; the citation must still retain the original source type, locator and hash.

`validate_comparison` now permits precisely that additional case, with a case-insensitive section
comparison. Other full-text sections cannot be relabelled abstract, metadata/body mismatches remain
invalid, and an abstract source cannot support a full-text evidence label. Producer membership,
paper/version, corpus and incomplete-context guards are unchanged. The source type continues to
describe acquisition provenance, not a semantic judgement about experimental support. Historical
acquisition-origin labels remain compatible.

The prompt, packet schema, model options, token counting and source assets were unchanged. No model
call or acquisition was performed, no historical response was edited, and no quality improvement is
claimed. The existing development result still contains 15 partial reports and zero complete reports.

## Verification

Before implementation, both new positive synthetic contracts failed with `evidence_level_mismatch`.
After implementation, all 14 evidence contracts pass. Seven new parameterized cases cover the two
abstract section spellings, three other full-text sections and two metadata mismatches. Existing
abstract-to-full-text, unsupplied citation, paper/version and missing-context checks also pass.

Offline replay used the original stored packets/responses, with network and subprocess calls denied:

| Stored development response | Result after correction |
| --- | --- |
| dev-05 | Still rejected: `evidence_level_mismatch` |
| dev-06 | Still rejected: `incomplete_context` |
| dev-07 | Still rejected: `evidence_level_mismatch` |
| dev-09 | Still rejected: `evidence_level_mismatch` |
| dev-10 | Still rejected: `evidence_level_mismatch`; a separate full-text claim cites an abstract source |

An in-memory subset containing only dev-10's five abstract-labelled findings validates while
preserving the full-text acquisition provenance of its explicitly located abstract. The complete
original response remains rejected. This is a structural compatibility check, not a source-support
judgement or a replacement evaluation outcome.

All 15 historical bundles verify under the corrected code. All 127 review-packet file hashes,
the three separate approval score artifacts, and the original evaluation summary remain unchanged.
The structured [verification receipt](../../../evals/reviews/claims-c1-c5-20261027/verification.json)
records the exact packet/response hashes and original summary/lock hashes.

Agent-run checks: locked Ruff lint/format, strict mypy (33 modules), pytest (**192 passed**, one
actual-model test deselected), JavaScript syntax and Git whitespace checks. Human task-success,
remaining claim, whole-pilot source/relevance and learning review remain separate and open.
