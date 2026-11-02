# T065 explicit synthesis description: distribution and convergence

**2 November 2026 — software reproduced; actual candidate unstarted.** The fixed forced-synthesis
limits description is packaged and verified with old/default behavior preserved. Public single
remains blocked. [Machine evidence](synthesis-limits-compatibility.json) records hashes and logs;
[T064](synthesis-limits-runtime.md) records the controlled runtime tests. These are software checks,
not model-quality, semantic/source, learning, comparison or release acceptance.

The application hash remains `c97fb0ee5389e2bc874eef20260b91f0125e95b45d1e6413072fc5d5bd617554`;
lock remains `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7` and checkpoint schema
remains `d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd`.
T064 commit `7a43d64` supplies 1,104 passing Python tests, one actual-model deselection and seven
UI checks. Application sources and tests are unchanged, so that full suite is reused. Ruff check,
format check (278 files) and extended mypy (55 files) pass again. Python 3.12.14, uv 0.12.5 and all
locked integration versions stay unchanged; no dependencies or frameworks were upgraded.

The final wheel SHA-256 is `2dbd5000767f3e9fb65f7038915085bacd887938942aef35ce50ad0a5ff47c76`.
It was built offline with cached setuptools 84.2.0 and final README metadata. Packaging now includes
`agent-synthesis-limits-profile.json` in the wheel, Docker copy list and Docker context allowlist.
The previous temporary Python environment had lost pyvenv.cfg, so uv refused its externally
managed installation. No override or managed-Python mutation followed. A fresh valid environment's
offline dependency sync encountered missing cached langsmith 0.14.14; no network fallback occurred.
The application wheel was instead installed offline without dependencies into the fresh prefix.
A plain-path .pth shares the existing project's locked dependency directory without processing
its editable .pth files. The verifier checks that the application imports from the new prefix.
This verifies the installed application against existing locked dependencies; it is not evidence
of a fresh complete host dependency installation.

The arm64 container image is
`sha256:17e2bda58dd34697e96f2b2850214832dff74c3e3ac2ca6f5d54c3a531b18457`.
It installs the final wheel offline into the existing locked dependency base
`sha256:73ef44c40b2d2557815fd9dbd6e9a7794d125571b15fdffc70fbcd96d1ce0d1a`.
Build uses no network or base pulls. Checks use no network, a read-only root, 512 MiB memory,
128 PID limit, dropped capabilities, no-new-privileges and a 32 MiB temporary mount. This is
reproduction from an existing dependency base, not a full fresh repository Dockerfile build.

Both installed environments pass the passive verifier and standard installed-package checks:

- New explicit/old conditional/legacy findings profiles, exact phase definitions and portable
  identities reproduce. First four counter wires remain identical; only the final description
  differs. Raw bounded schema, three-gap maximum, research definitions and instructions stay fixed.
- Passive verification denies network, subprocess, database connections, directory creation and
  file writes. Imports/help/doctor leave the empty working directory empty. New candidate paths
  remain absent; no fixture qualification is promoted.
- The historical T049 bundle retains its two citations, no model findings, 12,434 known input and
  one unresolved charge. Its failure is preserved. Empty UI/ASGI/corpora checks are passive;
  migrations occur only in the standard verifier's explicit temporary journal.

The project-owned local app was refreshed to current sources. Page and modes endpoints return
HTTP 200 on loopback port 8002: fixed is enabled/default, single is disabled (`single_mode_not_ready`).
No research or model request was submitted. Cached original source bytes, passages, retrieval index
and model/tokenizer identities verify read-only; this is not an independent human source audit.
The initial agent research wire still equals T049 byte-for-byte.

All **824 prior pinned files/receipts** match. The passive historical verifier checks fourteen T061
roots, all eighteen outcomes, exact source/wire/usage/assessment records and failed combined
readiness: counter 5/5, research 10/10, synthesis 2/3, no agent. Its four-gap response still fails the
three-gap validator; full-schema acceptance does not change that outcome. Known totals remain
55,051 input / 649 output / eleven tools / zero unresolved. Old code-bound readiness is stale and
is not refreshed. Old profiles, frozen harnesses, baseline pointers and T049 unknown usage remain
intact. All fifteen frozen T019 slots are unstarted and all eight human learning rows remain Pending.

The scoped Spec Kit review covers fifteen requirements, six success criteria, thirteen scenarios,
65 task descriptions, eight plan phases and five principles. Three partial acceptance gaps remain:
HIGH actual candidate/native/agent evidence (INV-005/006, SC-002/004); HIGH comparison/input/review
work (INV-013, SC-005, existing T030/T031/T020); MEDIUM human learning (INV-014, SC-006, existing
Pending rows). No new software contradiction, unrequested component or constitutional exception
was found. This is scoped engineering review, not an independent audit of every historical claim.
Convergence appends only **T066 under Phase 18**; tracked work is not duplicated. Requirements
checklist remains sixteen checked/zero open; no reviewer marker, spec, plan or constitution changed.
No extension hooks are registered.

The [separate prepared trial](../../investigate-synthesis-limits-trial-plan.md) requires a new
exclusive tested/frozen/committed harness before any request. It preserves original expectations,
question, nine criteria and ceilings. One fresh counter-five, research-ten and synthesis-three batch
precede at most one original agent check; any unsuccessful phase stops the sequence. T061's gate
cannot be reused. Limits remain 28 models, 300,000 input, 6,304 output, 34 tools, 1,440 active seconds,
140 identity/chat HTTP attempts and zero retries/repairs/warmups/comparison roots. T065 does not
execute it or enable single mode. Actual provider/source requests and real qualification writes
are zero. No GitHub workflow, push or release occurred.
