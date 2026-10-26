# Feature register

| Feature | Current state | Evidence / next gate |
| --- | --- | --- |
| Constitution v0.1.0 | Draft | Derived from the guide; user adoption and ratification date pending. |
| Discover / `001-discover-research` | T001–T006 implemented within scope | Canonical CLI is `research-discovery-assistant`. Strict records, explicit migrations, immutable evidence journal and shared budget service pass 65 deterministic checks. Pilot scope/review fields are recorded; no real papers collected. See [current evidence](evidence/discover/records-and-control.md). T007–T025 remain pending. |
| Investigate | Roadmap only | Separate INV specification after Discover gate; no LangChain integration exists here. |
| Coordinate | Roadmap only | Separate COO specification after bounded-agent gate; no LangGraph graph exists here. |
| Remember and Improve | Roadmap only | Separate MEM specification; no preference or feedback store exists here. |

The active Spec Kit feature is independent of Git branch state. The author specification-quality
review is 15/15, all 15 functional requirements have task references and the custom 12-item design
checklist remains unchanged and pending reviewer action. The constitution remains a draft pending
formal adoption. The user's authorization permits implementation; it does not fabricate individual
review outcomes. No corpus audit, model-quality result or learner assessment is marked passed.

Verification: `specify integration status --json` returned `ok` with zero missing, modified or invalid
managed paths. Spec Kit prerequisite resolution found the specification, plan, research, data model,
contracts, quickstart and tasks. Local documentation links resolved. The constitution ratification
date is intentionally pending rather than fabricated. Those earlier results are setup/document
checks; the linked T001 evidence separately records the new software checks.
