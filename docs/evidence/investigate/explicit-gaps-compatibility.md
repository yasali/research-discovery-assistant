# T070 explicit-gap guidance: distribution and convergence

**2 November 2026 — software reproduced; actual candidate unstarted.** The new fixed conditional-gap
description is packaged and verified alongside old/default behavior. Public single remains blocked.
[Machine evidence](explicit-gaps-compatibility.json) records hashes, logs and authorized packaging
changes; [T069 runtime evidence](explicit-gaps-runtime.md) records the controlled transport tests.
These are software checks, not actual-model, source/semantic, human, comparison or release acceptance.

Application SHA-256 remains `8b2a8bce6504624ba4e82ccac2887b40be52f77e98d52e817ddc07c3525850af`;
lock remains `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7` and checkpoint schema
remains `d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd`.
T069 commit `9ce8149` supplies **1,284 passing Python tests / one actual-model deselection and seven
UI checks**. Application sources/tests are unchanged, so that full suite is reused. Ruff check,
format check and extended mypy (56 files) pass again. Python 3.12.14, uv 0.12.5 and locked integration
versions remain unchanged. No dependency, framework or provider/runtime/model upgrade occurred.

## Packaging reproduction

The final wheel SHA-256 is `bda88b74fcfaad565f35a38a81ddcebf85cd049f8410f06417c5d9c4ab6ec1c5`.
The initial isolated offline resolver lacked cached setuptools 84.2.0. The exact existing cached
84.2.0 backend was then selected explicitly and invoked through its PEP 517 build entry point,
with network/subprocess provisioning denied. No network fallback or backend upgrade occurred.
The wheel includes final README metadata and agent-synthesis-gaps-profile.json; Docker's copy list
and context allowlist also include the new config. Package source identity matches T069.

The host wheel is installed offline without dependencies into a fresh valid environment. Its
plain-path .pth shares the project's existing locked dependency directory without processing that
directory's editable .pth files. The verifier confirms the application imports from the new prefix.
This verifies installed application behavior against existing locked dependencies, not a fresh
complete host dependency installation. Managed Python remains untouched.

The arm64 image is `sha256:b1f7ec2b8b0c94d38cec4a9cc571dbd8ee64b7e51e3e39f255a6dead79c3a819`,
built from existing locked dependency base
`sha256:73ef44c40b2d2557815fd9dbd6e9a7794d125571b15fdffc70fbcd96d1ce0d1a` plus the final wheel.
The build has no network or base pulls. Verification has no network, a read-only root, 512 MiB
memory, 128-PID limit, dropped capabilities, no-new-privileges and a 32 MiB temporary mount. This
reproduces the installed wheel from an existing dependency base; it is not a fresh build of the
repository Dockerfile or a fresh dependency resolution.

Both installed environments pass passive and standard installed-package checks. New gaps, old
limits, old conditional and legacy findings identities reproduce. Runtime/result/phase bindings
and first-four counting-wire parity remain exact; only declared final descriptions differ.
Schemas, three-gap bound and original conditional validity are unchanged. The old T049 bundle
retains two citations, no model findings, 12,434 known input and one unresolved charge. The T066
bundle retains its failed missing-gap result, two source citations, no model findings and known
5,826 input. Passive checks deny network, SQLite connections, subprocesses, directory creation and
file writes; help/doctor leave the empty directory empty. Standard UI/ASGI/corpora reads stay
passive, with migrations only in an explicitly created temporary verification journal.

The project-owned local interface was refreshed. Page and modes endpoints return HTTP 200 at
loopback port 8002: fixed is enabled/default and single remains single_mode_not_ready. No research
or model task was submitted. Cached original source bytes, passages, index and model/tokenizer
assets validate read-only. This is technical identity verification, not a human source audit. The
initial agent research wire still reconstructs T049 byte-for-byte.

## Historical preservation

All **982 protected artifact pins** match. T066's frozen manifest originally included four active
packaging files: README.md, pyproject.toml, Dockerfile and .dockerignore. T070 is authorized to update
those for packaging and truthful status. Their exact old bytes were retrieved from checkpoint
518a766, checked against the original expected hashes, and preserved as independent frozen
snapshots. Before/after hashes and snapshot paths are explicit in machine evidence and the new
prepared plan. The archived manifest, receipts, results and all original expected hashes remain
unchanged. Do not describe new active packaging as old bytes or claim all 984 earlier paths still
match their working-tree contents.

Fresh passive verification checks all fifteen T066 roots, exact wires/source snapshots/passages,
usage journals, assessments, original criteria and failed report/bundle. Its manifest's 832 pins
verify as 828 unchanged live artifacts plus four exact frozen packaging files. T066 stays counter
5/5, research 10/10, synthesis 3/3, failed agent: 20 calls / 99 HTTP-200 requests / 61,153 input /
944 output / twelve tools / zero unresolved. Its partial finding still fails full and bounded
validators for omitted explicit gaps. Old code-bound readiness remains stale and is never refreshed.
T061's failed 2/3 supplemental gate and T049 unknown charge are preserved. New actual qualification
and experiment namespaces remain absent. All fifteen T019 slots are unstarted; all eight human
learning rows remain Pending.

## Scoped convergence and next checkpoint

The Spec Kit review covers fifteen requirements, six success criteria, thirteen scenarios, seventy
task descriptions, eight plan phases and five principles. Three partial gaps remain: HIGH new
actual native/agent evidence (INV-005/006, SC-002/004); HIGH comparison/input/review work (INV-013,
SC-005, existing T030/T031/T020); MEDIUM human learning (INV-014, SC-006, existing Pending rows).
No new software contradiction, unrequested component or constitutional exception was found.
This is scoped engineering review, not an independent audit of every historical research claim.
Convergence appends only **T071 under Phase 21**. No reviewer marker, spec, plan or constitution
changes; requirements checklist remains sixteen checked/zero open and extension hooks are absent.

The [separately prepared trial](../../investigate-explicit-gaps-trial-plan.md) pins current and
historical packaging separately and requires a new exclusive tested/frozen/committed harness before
requests. Original question/nine criteria/expectations/ceilings remain exact. One fresh counter-five,
research-ten and synthesis-three batch precede at most one original agent check. Any unsuccessful
phase stops. Limits remain 28 models, 300,000 input, 6,304 output, 34 tools, 1,440 active seconds,
140 identity/chat HTTP attempts and zero retries/repairs/warmups/comparison roots. T066 readiness
cannot be reused. T070 does not execute that sequence or enable public single. Actual provider/
source requests and real qualification writes are zero; no workflow, push or release occurred.
