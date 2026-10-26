# Feature register

| Feature | Current state | Evidence / next gate |
| --- | --- | --- |
| Constitution v1.0.0 | Ratified 2026-10-26 | Explicit user approval of the constitution and all pending drafts. Principles unchanged. |
| Discover / `001-discover-research` | Foundation, source adapters and frozen search implemented | 104 deterministic tests; 50 live metadata records, 42 abstracts, 200 passages, one licensed full text. Local CLI/API/UI search verified. [Search evidence](evidence/discover/frozen-search.md), [pilot import](evidence/discover/pilot-import.md). T008 metadata pilot is complete; T009 is short by four texts and its next import hit a rate limit; comparisons and subsequent tasks are next. |
| Investigate | Roadmap | Separate INV specification after Discover acceptance; no LangChain integration here. |
| Coordinate | Roadmap | Separate COO specification after bounded-agent acceptance; no LangGraph graph here. |
| Remember and Improve | Roadmap | Separate MEM specification; no preference or feedback store here. |

The user explicitly approved the constitution, specification, plan, supporting drafts and twelve
reviewer-owned design criteria on 26 October 2026. This is blanket document approval, not a claim
of item-by-item reviewer activity, source/semantic audit, model quality or learner mastery.
The active Spec Kit feature remains independent of the Git branch. Earlier setup and foundation
checks are preserved in their dated evidence records; current software results are linked above.
