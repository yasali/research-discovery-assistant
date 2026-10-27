# Implementation roadmap

The user assigned the whole project on 26 October 2026. Implementation follows guide Section 7,
with feature-specific requirements and tasks. This is a delivery roadmap, not completed work.

| Feature | Spec / requirement prefix | Delivery and entry gate |
| --- | --- | --- |
| Discover | `001-discover-research` / DSC | Active: frozen corpus, search, fixed cited comparison, local UI, durable limits and evaluation records. Review the specification/design and first task before code. |
| Investigate | Inactive draft `002-investigate-research` / INV | Preserve the interrupted design; Discover remains active. Future work: real LangChain model integration, typed tools, `create_agent`, structured report, middleware accounting, direct/MCP parity and the controlled development experiment. |
| Coordinate | Future feature / COO | After the bounded single-agent gate: explicit LangGraph parent/worker state, one to three tested LangChain workers, validated evidence packets, root reservations, partial failure and recovery drills. |
| Remember and Improve | Future feature / MEM | Separate task/preferences/feedback stores, explicit save/edit/delete and isolation, reviewed feedback-to-regression trail, frozen comparison, architecture decision and reproducible release. |

Final evaluation requires reviewed task labels and manual claim audits. Coding, dependency imports
and passing controlled fixtures alone cannot complete those gates. Keep the fixed mode supported
even if later agent modes are implemented. No default-mode performance claim is made in advance.

The [sequencing status](engineering-sequencing.md) preserves the interrupted proposal and records
the latest instruction to keep Discover active. Human scientific and learning evidence remains open.

See [handover](handover.md), [active spec](../specs/001-discover-research/spec.md) and
[task list](../specs/001-discover-research/tasks.md).
