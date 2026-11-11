# Compact workspace preview verification

11 November2026. [Specification and design](../../../specs/005-research-workspace/spec.md) precede
the standalone [preview](../../ui/research-workspace-preview/index.html). This checkpoint implements
the compact green/editorial layout outside the qualified application package. No research runtime
or source-bound activation was altered. It is a design preview, not production UI integration.

Verified in the actual in-app browser:

- Desktop1280×720: question ends at373.70px, mode at551.70px, action row at692.70px;
  all fit without scrolling. Page width1280px. No unlabelled input/select/textarea fields.
- Mobile390×844: page width390px with no horizontal overflow, including Coordinate's two-worker
  summary. Question controls and reading panel stack; a mobile screenshot was visually inspected.
- Fixed initially selected; examples fill only the question. Single has its own description;
  Coordinate reveals1/2 workers and disables3. Both worker selections were exercised.
- Empty-question action shows an inline error and focuses the question. Reversed dates are
  blocked. Valid dates/full-text selection remain after disclosure collapse; Enter reopens it.
- A prepared Coordinate comparison shows the exact question/scope/mode/two workers. A keyword
  search preview stays distinct from mode-driven comparison. Both explicitly state no research,
  model call or saved data. Mobile comparison and refresh/reset were checked. Temporary viewport
  override was reset, and the clean desktop preview is retained as a browser deliverable.
- JavaScript syntax check and git whitespace check passed. Source inspection found no API/network
  client, persisted storage or innerHTML sink. No real research/save/delete/review action was run.

[Measured record](workspace-preview.json) binds exact preview asset and local screenshot hashes.
Original browser checks/screenshots are under experiments/ui-workspace/20261111-v1/. Initial
server bind and a Python loopback read encountered sandbox permissions; the authorized loopback
server started through escalation, and curl collected the passive API reads. These were environment
restrictions, not hidden application passes. Final browser and API checks succeeded.

Existing package0212db0f… and lock9a3b277… are unchanged. Immutable Single689e852b… and
Coordinatea5334692… proof files retain their exact hash-named bytes. Passive API confirms Fixed
default, Single enabled and Coordinate counts1/2 enabled. Full backend tests were not rerun for
this standalone preview; their [prior2930/255/28 evidence](../closure/static-schema-final.md)
retains its original source/lock scope. No new actual-model, research-quality, human-usability,
scientific/source/learning/held-out or release acceptance is claimed.

To view: use http://127.0.0.1:8004/ while the preview server is running. From the isolated checkout,
restart with `.venv/bin/python -m http.server 8004 --bind 127.0.0.1 --directory docs/ui/research-workspace-preview`.
The working research application remains at http://127.0.0.1:8003/. Production promotion is a separate
source-changing checkpoint: retain all current search/report/evidence/personal controls and require
fresh actual source-bound qualification before agent execution on an altered package.
