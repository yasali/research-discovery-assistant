# Investigate software acceptance snapshot — 31 October 2026

**Software reproduction passed; full feature/research acceptance remains open.** T021 records
checks of the current implementation. It does not accept the failed actual-agent trials, qualify
a new model/runtime, supply human evidence or close T020.

| Check | Observed evidence | Limit |
| --- | --- | --- |
| Locked software suite | 688 Python tests passed, one actual-model test deselected; Ruff lint/format and mypy over 50 modules passed | Controlled fixtures do not measure model or research quality. |
| UI fixtures | Seven Node fixtures and JavaScript syntax passed | No actual research generation. |
| Installed wheel | Offline isolated build, no-dependency reinstall, source/package identity, passive imports/help/diagnostics/UI and saved bundles passed | Explicit migration smoke used temporary storage only. |
| Frozen history | 450 pinned prior files/receipts unchanged; fifteen fixed bundles, 127 review-packet hashes and 248 native experiment files verified | Earlier failures/partials and original uncertain consumption retained. |
| Container build | Docker Engine 29.8.0, pinned existing Python/uv manifests, unchanged locked packages, linux/arm64 build passed | Other CPU architectures/platforms were not executed. No image push/release. |
| Read-only container | `--read-only --network none`: doctor/help, empty UI, disabled single mode, six configuration hashes, source/lock identity, one fixed and one uncertain single bundle passed | No host data/model mount, inference, source request or directory provisioning. |
| Container migration | Existing `verify_installed.py` passed with only `/tmp` writable as tmpfs and networking disabled | Explicit temporary migration; active application schema/storage untouched. |
| Passive browser | Current localhost app shows fixed selected, single disabled with reason, saved dev-04 partial, original usage, trace and separately loaded review record | Existing attributed review is historical; task success remains unmeasured. No new research root or POST. |

The container copy list previously included only `model-profile.json`, while package metadata now
requires six model/agent configuration files. The Dockerfile now copies all six explicitly, with
the existing allowlist in `.dockerignore`. No dependency or base image upgrade was introduced.
The native app was restarted with the verified source package on `http://127.0.0.1:8002/`.

The verified local image is `research-discovery-assistant:verify-20261031`, image ID
`sha256:56da5ada7727a1558261204eeffe16d9b4d0fcf8ac1c42c42e5704233a9f779b`.
Package SHA-256 is `b5fd819a65b46623de9ac685625774ec0e271a64587b9660071cad285f12d711`;
lock SHA-256 is `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.
The build may fetch only the existing locked software packages; runtime checks used no networking.

The browser read retained dev-04's historical 6 tool attempts / 1 model call / 9,538 input / 578
output / 0 unresolved, original partial status and unreviewed report label. Its separate attributed
record shows 3/3 audited claims supported and 3/3 coverage, with task success unmeasured. Reading
that record is not a new semantic/source review or independent verification of its attribution.

Skipped deliberately: fresh actual-model/provider/source checks, qualification refresh, the fifteen
T020 comparison roots, human learning assessment, corpus expansion, held-out evaluation, architecture
superiority and release. T014 failed because a research tool was proposed during forced synthesis;
T025 failed with HTTP 500 and one uncertain reservation. T026 diagnostics preserve safe failure
information for future work but cannot recover the old missing error body or establish its cause.
Public single execution remains `single_mode_not_ready`. A new prediction/source/cache record and
separately bounded actual-agent investigation remain necessary before a qualified comparison.

[Comparison control evidence](comparison-controls.md), [historical actual-agent assessment](agent.md),
[finish-only trial](synthesis-only.md), [provider diagnostics](provider-diagnostics.md), and
[human learning record](../../learning/investigate/progress.md) preserve those distinct gates.
No GitHub workflow was created. Verification, commits and the local image do not publish/release.
