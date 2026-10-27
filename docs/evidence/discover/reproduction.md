# Packaging, CI and container reproduction — 27 October 2026

T024 adds pinned CI, a bounded Docker context, an installed-wheel smoke and the local runbook.
Python remains 3.12.14 and uv remains 0.12.5; project dependency versions and `uv.lock` are unchanged.
The wheel now includes the lockfile and public model-profile metadata under its installation prefix,
alongside templates/static files and Python migration resources. Defaults resolve that profile outside
the checkout. No model weights, tokenizer asset files, corpus bytes, credentials or evaluation labels
are bundled into the image.

The [official uv Docker guide](https://docs.astral.sh/uv/guides/integration/docker/) documents locked
sync, non-editable installs and digest pinning. The Python 3.12.14-slim-bookworm manifest and uv 0.12.5
manifest were read from their public registries and pinned by digest in `Dockerfile`. CI action commits
were resolved from the official [checkout](https://github.com/actions/checkout/releases/tag/v7.0.1)
and [setup-uv](https://github.com/astral-sh/setup-uv/releases/tag/v10.3.2) releases. Actions are pinned;
setup-uv still installs the project's existing 0.12.5 tool, not a newer uv release. CI has read-only
repository permissions and disables persisted checkout credentials.

Agent-run evidence:

- Locked Ruff, format, strict mypy and **184 pytest tests pass; one actual-model test is deselected**.
- Wheel build succeeds. An isolated temporary environment installs the exact hash-checked exported
  runtime requirements and the wheel. From an empty working directory, `scripts/verify_installed.py`
  passes lock/profile, read-only doctor, empty ASGI UI/static/corpus reads and explicit packaged
  migrations. Provider calls: **zero**. No default `data/` is created by imports/doctor/UI reads.
- The installed lock hash matches the repository:
  `ce9281583e5400203e3a013c4fa13259fe27468510a4019b7110b4bd36d3f735`.
- Docker Desktop's installed engine was initially stopped; it was started through its CLI without
  changing settings. Engine observed: **29.8.0**. The image builds successfully from the pinned bases;
  build context was **437.22 kB**, with an allowlist excluding local data/model/source/cache content.
- The initial T024 image had manifest-list digest
  `sha256:9fceda30d6bdc8e8a459fa0e5ac72cc5560c35c4a2f663848e3eff91bc9c0f11`.
  After T026/T027, the final rebuilt `research-discovery-assistant:verify-20261027` image has image
  ID `sha256:e46120ee065b029c828d2d6648be232ad425d532e4749f26bb3764fb43ce46d1`
  (an image/config ID, not the earlier manifest-list digest). The installed-wheel smoke was rerun
  against both the final native wheel and this rebuilt image; both passed with zero provider calls.
- `docker run --rm --read-only --network none ... doctor --json` exits 0 with missing corpus/storage,
  Python 3.12.14, SQLite 3.40.1 and model readiness explicitly not checked.
- The installed smoke also passes inside that network-disabled/read-only image, using only a
  temporary filesystem for the explicitly requested migration. Provider calls remain zero.
- Workflow YAML parses with the intended push/pull-request events, quality/container jobs and
  read-only permissions. GitHub-hosted execution was not triggered because no push is authorized.

An initial packaging invocation was blocked by sandbox DNS and succeeded with authorized registry
access. An initial smoke invocation used a placeholder expected hash and stopped at that assertion;
the actual-hash rerun passed. Neither event produced a scientific result or a model call.

Container checks cover software/packaging, not local-model connectivity or claim quality. The
application's literal-loopback model policy remains unchanged. Native local serving is the verified
UI/model deployment; a container needs an explicitly arranged compatible loopback runtime. No
non-loopback endpoint exception or public listener was added. Final browser verification limits are
recorded in `run-provenance.md`; all scientific/label/source/claim gates remain separate.
