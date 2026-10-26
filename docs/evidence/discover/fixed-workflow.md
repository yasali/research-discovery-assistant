# Fixed workflow checkpoint — 26 October 2026

T017 implements the frozen-source service pipeline: claim one queued task, search at most ten
papers, select at most five, retrieve at most four matching passages per selected paper, pack
complete bounded evidence, generate once, validate producer citation membership and publish.
There is no hidden repair, source acquisition, adaptive agent or automatic retry.

All tool/model dispatch uses the task's original durable ledger. Unknown model usage retains its
reservation. Missing synthesis capacity, no matches, invalid citations and expired deadlines produce
typed partial reports with available verified evidence and no invented synthesis. Source changes
and usage overruns produce failed diagnostic reports. Cancellation prevents late publication.

The report, packing record and run provenance are immutable content-addressed JSON objects under
ignored `data/runs/`. A single journal transaction records the report/manifest hashes and terminal
state, serialized with cancellation. Objects written before a rolled-back transaction are unreferenced
and are not published reports. Saved reads verify hashes, packet/request/prompt binding, ownership,
corpus identity and the cited source bytes. Source/model text never supplies ownership or paths.
The report's gaps capacity includes model gaps plus host context/missingness notices without truncation.

Agent-run software checks: Ruff, Ruff format and strict mypy passed; pytest passed **145 tests,
one live-model test deselected**. Ten controlled workflow scenarios cover partial metadata-only
results, fabricated citations, empty search, model/tool budget exhaustion, late cancellation,
changed source bytes, usage overrun, deadline expiry and unknown usage. The valid fixture also
tests report, provenance and packet tampering, foreign ownership and duplicate execution.
These are software fixtures; no research-quality pass or human semantic review is inferred.

The service is not yet exposed as a comparison UI/CLI. T018 adds presentation/export and T019 adds
public task control and crash recovery. T020 extends operational trace/provenance validation.
This checkpoint records on-disk package content hashes, Git revision when available, lock/config,
corpus/index, prompt, response hash and observed/reserved usage. It does not yet claim a complete
portable reproduction bundle or protection against edits to already-loaded server modules.
