# Feature register

| Feature | Current state | Evidence / next gate |
| --- | --- | --- |
| Constitution v0.1.0 | Draft | Derived from the guide; user adoption and ratification date pending. |
| Discover / `001-discover-research` | Specification/design/tasks drafted | Author spec-quality review 15/15; all 15 functional requirements map to 25 ordered tasks; cross-artifact review found no technical constitution conflict or uncovered functional requirement. The custom 12-item design checklist is reviewer-owned and pending. First task T001 is defined but unexecuted. |
| Investigate | Roadmap only | Separate INV specification after Discover gate; no LangChain integration exists here. |
| Coordinate | Roadmap only | Separate COO specification after bounded-agent gate; no LangGraph graph exists here. |
| Remember and Improve | Roadmap only | Separate MEM specification; no preference or feedback store exists here. |

The active Spec Kit feature is independent of Git branch state. No application test, corpus audit,
model-quality result or user learning assessment is recorded as passed at this checkpoint.

Verification: `specify integration status --json` returned `ok` with zero missing, modified or invalid
managed paths. Spec Kit prerequisite resolution found the specification, plan, research, data model,
contracts, quickstart and tasks. Local documentation links resolved. The constitution ratification
date is intentionally pending rather than fabricated. These are setup/document checks only.
