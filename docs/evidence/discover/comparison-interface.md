# Comparison interface and export — 26 October 2026

T018 exposes the fixed workflow through the local interface. A comparison creates a host-owned
root task; polling and saved `?run=TASK_ID` URLs only read it. The interface displays active/partial/
completed/failed/cancelled states, reported/reserved usage, gaps, source access, comparison dimensions,
evidence levels, inference labels, qualifiers and uncertainty. Citation controls open exact excerpts,
locators, paper/version hashes and recorded source/licence information. All dynamic text uses
`textContent`; source and model HTML is never executed.

The Markdown download reads the saved report and verifies its artifact/source identities first.
It preserves units, denominators, missing dimensions, uncertainty, limitations, disagreements,
corpus date, exact evidence and run/configuration hashes. Untrusted Markdown syntax and HTML are
escaped. Different populations/splits/metrics are not assigned a cross-study ranking.

Minimal task creation/status/cancel/export routes were necessary to connect this interface. Owner
identity and limits are host supplied; public request extras are rejected. One local in-process
run is admitted at a time. Loopback Host validation, exact same-origin browser POST checks and
JSON-only writes prevent an unrelated page from starting local inference through a form. This is
the specified single-user local deployment, not production authentication. Status reads never
resume jobs. Graceful server shutdown cancels its own jobs. Full crash resume/CLI control remain
T019 work and are not marked complete by this interface checkpoint.

Prompt packing runs as bounded read-only worker-thread work under the original deadline, so it
cannot block the server's cancellation endpoint. Cancelled packing cannot dispatch a model call.

Agent checks: Ruff, format, strict mypy, JavaScript syntax check and **148 passing pytest tests,
one actual-model test deselected**. Added checks cover API ownership rejection, cross-origin/Host/
content-type rejection, saved read/export without inference, report dimension/uncertainty escaping
and cancellation while packing is deliberately blocked. Source/model fixtures establish software
behaviour only; semantic support is not scored.

Actual browser check at `127.0.0.1:8002`: the fifty-paper/five-text frozen pilot loads; a nonsense
query creates a saved partial `no_matching_papers` result with one tool attempt and zero model calls.
An explicitly zero-model-capacity diagnostic (`task:801e8dc7474e4bee9298d8bf6fa6b21e`) retrieves
evidence and returns a partial `budget_exhausted` report: six tool attempts, six retained passages,
zero model calls, zero unresolved reservations. Its saved page reloads without inference; an exact
abstract opens with source/version/hash and source provenance. Status/export both return HTTP 200;
the Markdown download was 15,914 bytes before the final descriptive heading update. Browser proof
was saved locally as `/tmp/research-discovery-comparison-ui.png`.

No research model run, model tuning, reviewed development scoring, human relevance/source review
or scientific-quality acceptance is claimed here. T013 and the Discover gate remain open.
