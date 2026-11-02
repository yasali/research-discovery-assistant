# T075 required-gap distribution and convergence — 2 November 2026

The required-gap profile is packaged and reproduced with all previous profiles. Public single
remains blocked and the next actual candidate is unstarted. [Machine evidence](required-gaps-compatibility.json)
records exact identities, archives and logs; [T074](required-gaps-runtime.md) records the runtime
checks. These are software checks, not model-quality, source/semantic, human or release acceptance.

Application SHA-256 stays `2b95fe0cf370c1d22710d2e30d4b47408a847dffb2669dbec2bdf6410d4d48c1`;
lock stays `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`, checkpoint schema
stays `d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd`. T074's unchanged
sources/tests retain **1,495 Python passes / one actual-model deselection and seven UI passes**.
Ruff/format and extended mypy (57 files) pass again. Python 3.12.14, uv 0.12.5, locked dependencies
and Spec Kit remain unchanged. Only four declared packaging/status files change in this increment.

The wheel SHA-256 is `fa1f62d2a90960d02dd9e5e3f8cab12198ea2965bd3915b35129e16c36864a33`.
It is built from a clean temporary source copy through the exact cached setuptools 84.2.0 PEP 517
backend with network/subprocess provisioning denied. It contains the exact new profile bytes.
The repository Dockerfile copy list and context allowlist include that config. The wheel is
installed offline without dependencies into a fresh valid application prefix. A plain-path .pth
shares the existing locked dependency directory without processing its editable .pth files.
Application origin is verified inside the new prefix; this is not a fresh complete host dependency
installation. Managed Python is untouched.

The arm64 image is `sha256:01d596a3e1d4a79799f3c46884ba112349c5cae3637bef486fe282315076f3b7`,
using existing dependency base
`sha256:73ef44c40b2d2557815fd9dbd6e9a7794d125571b15fdffc70fbcd96d1ce0d1a` plus that exact wheel.
The build uses the cached base with pulls disabled and network-disabled build steps. Runs disable
networking and pulls. Checks run with a read-only root, 512 MiB memory,
128-PID limit, all capabilities dropped, no-new-privileges and a 32 MiB disposable temporary mount.
This reproduces the installed application from an existing locked base; it is not a fresh build
of the repository Dockerfile or a new dependency resolution.

Both installations pass write/network/database/subprocess/mkdir-denied passive checks, twenty-four
full/old/new gap-contract checks, all four conditional identities, legacy findings, phase/runtime/
result readers and counting parity. New complete [] accepts, new forced omission rejects and old
interpretations stay exact. T049/T066/T071 failed bundles verify with their original outcomes and
charges. Standard checks verify empty CLI/API/UI reads, fixed enabled/default, single blocked and
only an explicitly requested temporary migration. Installed checks need no model assets or live provider.

Source verification covers both historical fifteen-root sequences: exact counter/native/agent
wires, source manifests/passages, journals, producing-result linkage, receipts and original nine
criteria. T066/T071 native passes stay historical/code-stale; both failed partial proposals still
omit gaps and reject unchanged. Their claim-free insufficient reports remain intact. T049's live
read-only journal retains one unknown charge and 12,434 input; T066's old live usage remains 5,826
input/278 output, two models/one tool and zero unresolved. No receipt or charge is refreshed.

All **1,161 protected files** match. Four authorized active packaging changes are separately hashed
against exact T071 execution-intent archives. T066's immutable manifest still resolves 828 live
files plus four checkpoint-518a766 packaging files; T071's resolves 990 live files plus four
then-active archived packaging files. Its frozen execution guard correctly rejects changed live
packaging. A separate passive auditor verifies the exact archived bytes and manifests; neither
the old execution guard nor a historical manifest is weakened or rewritten.

The [T076 declaration](../../investigate-required-gaps-trial-plan.md) prepares only one fresh
counter-five/research-ten/synthesis-three/at-most-one-agent sequence with the original question,
nine criteria, source snapshots, descriptions and ceilings. Only the forced native gaps presence/
default changes relative to T071. Its namespace/readiness is absent. A new exclusive tested,
frozen and committed harness plus pinned execution declaration is required before any request;
old harnesses cannot be reused as the new executor. Stop after the first unsuccessful phase or
that single sequence, retaining all denominators/usage. No actual provider/source request, asset
acquisition, warmup, retry, repair, real qualification write, push, release or workflow occurs here.

Scoped convergence retains actual-agent/public/comparison acceptance as open, with fifteen
comparison slots unstarted and eight human learning rows Pending. T030/T031/T020 retain their
existing gates; document approval supplies no source/semantic/human evidence. Convergence appends
only the separately prepared T076 assessment; its execution is not automatic.
