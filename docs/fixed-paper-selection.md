# Compare explicitly selected papers

In the local interface, use **Find papers**, select up to five result checkboxes, then choose
**Compare papers with citations**. The selection status shows the count. **Clear paper selection**,
a new search or a collection change removes the selection. Selection is disabled while a run is
active and is cleared when switching to Single. Saved report cards cannot select papers for a new
request. Without a selection, Fixed keeps its original top-five keyword route.

The CLI supports repeated registered IDs:

```sh
research-discovery-assistant run --corpus ACTUAL_CORPUS_ID --query "Compare the supplied evaluation evidence" \
  --paper REGISTERED_PAPER_ID_A --paper REGISTERED_PAPER_ID_B
```

Replace the placeholders with IDs from the chosen frozen corpus. `POST /api/tasks` accepts the same
explicit constraint:

```json
{
  "question": "Compare the supplied evaluation evidence",
  "corpus_id": "corpus:example",
  "mode": "fixed",
  "paper_ids": ["paper:exampleA", "paper:exampleB"]
}
```

Omit `paper_ids` to use the unchanged default request. When supplied, the list must contain one to
five unique registered IDs; order is preserved. Selection is supported only for Fixed. IDs mentioned
in question text are never interpreted automatically as selection or permission.

Existing date, article-type and stored-full-text filters still apply. Unknown IDs or filter
conflicts produce a recorded rejection with no substitute papers or model dispatch. Structurally
invalid requests are rejected before task creation. Source verification occurs inside one reserved
`paper-selection` operation, followed by the existing bounded passage retrieval and synthesis.
Recovery preserves selection, original usage and the original deadline without repeating a settled
selection. Empty or unavailable passages remain visible limitations, not permission to acquire text.

Selecting a paper does not guarantee matching passages, whole-paper coverage, citations or scientific
correctness. Reports still distinguish supplied metadata, abstracts, full text and missing context.
All model/source permissions, qualification checks and resource ceilings continue to apply.

The old failed T096 trial and its frozen protocol are unchanged. Its builders reject this input
until a separately declared protocol includes it; no old scope is retried or qualification refreshed.
The changed application source needs matching scoped qualification before further agent assessment.
Public Single remains blocked. [Engineering checks](evidence/investigate/fixed-paper-selection.md).
