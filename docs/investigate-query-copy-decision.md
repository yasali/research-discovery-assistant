# Decision after the approved ID-copy experiment — 29 October 2026

The approved one-run experiment improved the frozen native capability result from 5/10 to 9/10.
All ID prefixes were preserved. The remaining passage search supplied `query="exact"` rather than
the requested `query="evaluation"`; the host correctly returned an empty search result. The gate
still requires 10/10. See [actual evidence](evidence/investigate/id-copy-experiment.md).

## Approved next bounded experiment

Use the 9/10 experiment as the comparison parent and hold its ID-copy instruction fixed. Append
only this additional trusted instruction:

> Copy any query value explicitly requested by the user verbatim. In the phrase `exact query
> evaluation`, the query value is `evaluation`; `exact query` is the label, not the query value.
> Do not substitute another word for a supplied query value.

Version and pin a new plan before execution. Keep the same ten user prompts/expectations, frozen
fixtures and normalized seeds, model/digest, tool schemas, options and ceilings. Verify the entire
request delta against the 9/10 parent before each model reservation. Refresh counter qualification
only if package identity changes, run the ten tasks once and preserve all earlier outcomes.

Do not rewrite a model query, change the source index, relax the scorer, retry/repair a failure or
search multiple prompts. If all ten pass, freeze the explicitly approved combined instruction for
later runtime without another routine approval. Otherwise keep the gate closed and record another
decision. This is not a proposed model switch or a completed human learning exercise.

User decision: **approved on 29 October 2026**, by “approve snd continue”. The one actual batch completed at **10/10**; see [evidence](evidence/investigate/query-copy-experiment.md). The approved combined instruction is frozen for later runtime. T011 may proceed without another routine approval.
