# Research Discovery Assistant

A local research assistant for finding relevant papers and comparing them using inspectable source
passages. Development follows the [project guide](Research_Discovery_Assistant_Implementation_and_Learning_Guide.md)
and [Discover specification](specs/001-discover-research/spec.md).

## Current implementation

The package and evidence/control foundation (T001–T006) is implemented and verified. Available commands:

```bash
uv sync --locked
uv run research-discovery-assistant --help
uv run research-discovery-assistant --version
uv run research-discovery-assistant doctor
uv run research-discovery-assistant doctor --json
uv run research-discovery-assistant collect --config configs/topic.json --limit 5 --json
```

The project selects existing CPython 3.12.14 through `.python-version`; compatible runtime and
development dependencies are recorded in `uv.lock`. The Python import is `research_assistant`;
the executable is `research-discovery-assistant`.

`doctor` reports installed versions, data-path presence and configured model identity. It performs
no network request, inference, subprocess provisioning, database open/migration or data-directory
creation. Exit 0 means the diagnostic completed. Its `status: not_ready` accurately reflects the
current foundation: research workflows are not implemented, a corpus is not provisioned and model
compatibility is not checked. A present file/directory is labelled `present_unverified`; database
schema compatibility is not checked by this diagnostic.

Implemented library services include strict paper/source/passage/report contracts, explicit Alembic
migrations, immutable corpus publication, verified passage reads, owned task transitions and a
durable shared-budget ledger. Reservations are atomic, retries count, unknown usage stays charged
and crash recovery preserves the original deadline. These services are verified with synthetic
fixtures; source acquisition and model/tool dispatch adapters are still ahead.

Search, comparison, the HTTP UI, agent modes and preference controls arrive in subsequent tasks.
The [architecture diagrams](docs/architecture.md) describe those intended research flows.

## Explicit configuration

Defaults use `data/` relative to the current working directory and the earlier project's local
Ollama/Qwen3 Instruct candidate. An explicit TOML file can override these values:

```toml
data_dir = "../local-research-data"
model_endpoint = "http://127.0.0.1:11434"
model_tag = "qwen3:4b-instruct-2507-q4_K_M"
```

```bash
uv run research-discovery-assistant doctor --config /absolute/path/to/local.toml --json
```

Paths in a configuration file resolve relative to that file. Loading settings does not create
them. Settings are validated, unknown keys are rejected and errors do not echo configuration
values. This local-model configuration accepts literal loopback endpoints; public-source download
permissions will be enforced by a separate acquisition service.

## Development checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src/research_assistant
uv run pytest -q
```

The current checkpoint has **94 passing checks**, including read-only diagnostics, evidence/record
integrity, ownership, migrations, reservation races, retries, cancellation and actual child-process
exit recovery. See [current verification evidence](docs/evidence/discover/records-and-control.md)
and the [original foundation checkpoint](docs/evidence/discover/foundation.md).
Actual-model and live-source tests are separately marked and excluded by default.

## Specification and progress

Use the installed Spec Kit 1.1.3 Codex skills. The local active feature is
`specs/001-discover-research`; its selection is independent of Git branch names.

- [Feature register](docs/feature-register.md)
- [Ordered tasks and T001 contract](specs/001-discover-research/tasks.md)
- [Design and interface contracts](specs/001-discover-research/plan.md)
- [Source/code reuse inventory](docs/handover.md)
- [Whole-project roadmap](docs/implementation-roadmap.md)

The user authorized continuation on 26 October 2026 with the design checklist pending. Checklist
items remain reviewer-owned; software verification does not establish scientific claim quality or
learner mastery. Source adapters now support bounded OpenAlex collection/cursor recovery and
permission-recorded BioC parsing. Raw responses and normalized checkpoints stay under ignored
`data/raw/`; repeated completed collections read verified cached bytes without a network call.
`OPENALEX_API_KEY`, if supplied for cursor pagination, is sent in a header and never written to the
checkpoint. The first five-record check used no key. Full-text audits remain pending.
