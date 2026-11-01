# T061 execution harness preparation — 1 November 2026

The new scripts/synthesis_view_trial.py is separate from the preserved T055 harness. Its import
and default --check path perform no provider request. A strict execution declaration pins the
prepared plan, harness, preservation snapshot, wheel and harness checkpoint; provider execution
requires explicit --execute and an exclusive, non-reusable sequence-directory claim.

The ordered phases are counter, native_research, native_synthesis and agent. Counter shapes and
all thirteen native request bodies must match their expected bytes and order. Native requests
derive from the immutable original parent snapshots with only the declared copy-policy/final
instruction/tool deltas. Agent admission pins the initial T049 full-research wire, permits only
original full research or bounded forced finish, and denies duplicate wires or any call after
forced synthesis. Exact options, canonical JSON, schema/phase/instruction identity, endpoint,
routes, identity bodies, credentials, input bounds, phase/global time and chat/HTTP counts are
checked before transport. Host admission/accounting/source/response limits remain authoritative.

Native and agent summaries use their actual gate flags plus evidence kind. A fixture-labelled
pass cannot advance. A successful phase must agree with its saved result and observed chat count.
Every phase remains represented when later phases are unstarted. Prior outcomes, all old pointer
bytes, source/model assets and the frozen comparison are preserved; unknown usage cannot be
settled through provider logs. The existing v3 observer is used only for its supported counter
and agent phase labels; native phases retain existing safe adapter diagnostics.

Seventy new controlled cases verify denied mutations, wrong ordering/phase/identity, exact
research/final requests, timing and count ceilings, retry/final fences, immutable claims,
saved-result/count consistency, preflight tampering and import passivity. Initial collection
failed before the new harness existed. Corrected focused cases pass; no model adequacy is
inferred from them. Source application and lock hashes remain the T060 values; no new wheel
or application-source change is required. Full checks before freeze: **1,048 Python passed / one
actual-model deselected**, seven UI tests, Ruff lint/format and extended mypy (55 files) pass.
All 671 preserved pins match. Harness SHA-256 is
a84dacfafcbe8b351a7def636ac436c2aff2baea1e37a05a5dcaad70cbadc697.

The old listener PID 80271 is absent and port 11434 is not listening, confirmed through OS
metadata without provider requests or reading raw provider logs. The installed binary resolves
to /Applications/Ollama.app/Contents/Resources/ollama; its application metadata reports the pinned
0.40.11. After freezing the harness, start that same binary on the declared loopback endpoint
with asset pruning disabled. No model download, provider/runtime switch, inference-setting
change or warmup is included. Its first live identity checks belong to the admitted counter
phase; record the cold service start separately from any model-quality or performance claim.

The actual sequence remains unstarted until its frozen declaration passes read-only checks and
--execute is invoked. This document does not enable public single or accept T019, scientific,
source, human learning or release gates. The requirements checklist remains sixteen checked
author-quality items, with no reviewer marker changes and no registered extension hooks.
