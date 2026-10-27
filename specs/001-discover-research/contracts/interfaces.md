# Discover interface contracts

**Status**: CLI help/version, `doctor`, `collect`, `freeze`, `build-index`, `search`, `serve`, `import-text`, `inspect-rights`, `curate-pilot`, `model-check` and `model-smoke`
are implemented, together with `run`, `status`, `cancel`, `resume` and `export`. HTTP home, static
assets, corpus/search/paper/passage reads and task creation/status/cancel/resume/export are available.
Hash-checked trace reads and portable bundle export/inspection are also available.
Development evaluation, recorded-run comparison and independent claim-audit scoring are implemented;
unreviewed task/label files stop evaluation before dispatch.
Separate saved scores can be verified and inspected through CLI/API and the report's Saved reviews panel.

## CLI

Package/distribution: `research-discovery-assistant`; import package: `research_assistant`;
entry point: `research-discovery-assistant`. Every command provides help, validates input and returns typed
JSON on request. Exit 0 means the requested operation completed as reported, 2 means invalid
arguments/configuration, 1 means operation failure. Partial/empty run outcomes include explicit
status in JSON; they are not silently reported as a successful complete comparison.

| Command | Inputs and observable result |
| --- | --- |
| `doctor` | Read-only local configuration/runtime/store status with redacted details; no downloads, migration or inference. |
| `collect --config PATH --limit N` | Bounded approved topic query, raw snapshots and cursor checkpoint; stop at limit/end/free-allowance issue. |
| `freeze --collection ID` | Publish a cached unreviewed development snapshot; explicitly migrate local storage. |
| `serve --port PORT` | Bind local search/evidence interface to loopback; default port 8002. |
| `import-text --manifest PATH [--live]` | Explicit registered BioC acquisition with recorded licence/DOI/version; immutable derived collection; blocked/partial errors preserved. Completed cached imports need no network. `--retry-failed --live` allows one counted transient retry after any Retry-After; in-flight uncertainty blocks dispatch. `--reparse-cached SHA256` explicitly recovers a failed single-text parse from verified bytes without dispatch. |
| `inspect-rights --collection ID --paper ID --pmc ID [--live]` | Cached or explicitly live front-matter permission check; registered DOI/PMCID binding, no article body. |
| `curate-pilot --manifest PATH` | Offline explicit selection of at most fifty cached records, immutable lineage/exclusions; human review remains separate. |
| `build-index --corpus ID` | Deterministic versioned index over the selected frozen corpus; verify hashes before publication. |
| `search --query TEXT --corpus ID` | At most ten candidates with ranks, reasons and truthful source access. |
| `model-check` | Explicit read-only provider/asset identity and protocol-qualification status; zero inference. |
| `model-smoke [--qualify]` | Two public synthetic protocol probes under one isolated root ledger; optional local qualification stamp; no scientific-quality result. |
| `run --mode fixed --query TEXT --corpus ID` | New recorded root task and fixed workflow result/status/trace. Optional `--full-text-only`, `--year-from` and `--year-to` filters. `single` and `coordinated` remain unavailable until later features. |
| `status --run ID` | Read owned task/request/usage/checkpoint/report state without scheduling, migration, acquisition or inference. |
| `cancel --run ID` | Owner-authorized terminal cancellation; prevent new scheduling and late publication. |
| `resume --run ID` | Recover only compatible active crashed runs under original usage/deadline. |
| `eval --split dev --config PATH` | Portable per-task outputs/metrics, including errors; never discover/read held-out paths automatically. |
| `compare --runs ID...` | Compare recorded configurations/results; meaningful three-mode study follows later. |
| `claims --run ID` | Export exact report-bound material claim IDs, comparison context and citations for independent review. |
| `score --run ID --audits PATH [--review PATH]` | Validate supplied claim/task reviews, record a separate immutable score artifact and report explicit denominators; no inference or automatic semantic acceptance. |
| `reviews --run ID` | Read verified saved score records independently, with attribution, purpose and coverage. No new judgement, inference or report rewrite. |
| `export --run ID --format markdown` | Saved report with corpus date, citations, limitations and provenance. `--format bundle` emits a bounded portable inspection JSON document. |
| `inspect-bundle --path PATH` | Offline hash/link consistency check; no journal/source acquisition/inference. Original assets remain required to recheck raw sources. |

MCP is introduced by Investigate, not simulated in Discover. Its future adapter must preserve the
same registered-ID source policies and normalized service payloads.

## HTTP API and UI

Bind to `127.0.0.1:8002` by default. Discover is a local single-user app, not production multi-user
authentication. Trusted owner/task context is supplied by the server; never accept LLM-selected
ownership or ledger IDs. Reject unknown fields, invalid limits and unsupported modes before dispatch.
Limit request JSON to 64 KiB and questions to 2,000 characters before expensive work.

| Route | Contract |
| --- | --- |
| `GET /` | Accessible research form, source/corpus controls, results/evidence panels and status. |
| `GET /api/corpora` | Available immutable corpus IDs/dates/scope and source coverage. |
| `POST /api/search` | Validated question, filters and corpus; ranked candidates or empty result. |
| `GET /api/papers/{id}` | Registered paper metadata and availability, scoped to selected corpus. |
| `GET /api/papers/{id}/passages` | At most twenty archived passages for one registered paper; verified source bytes. |
| `GET /api/sources/{id}` | Registered source origin, licence, permission evidence and acquisition/parser provenance. |
| `GET /api/passages/{id}` | Exact registered passage/provenance; never arbitrary filesystem/URL access. |
| `POST /api/tasks` | Validate `ResearchRequest`, create/enqueue fixed run and return task ID/status. |
| `GET /api/tasks/{id}` | Read state/usage/report/trace; never starts or resumes work. |
| `POST /api/tasks/{id}/cancel` | Trusted-owner cancellation with durable terminal transition. |
| `POST /api/tasks/{id}/resume` | Explicit compatible crash recovery; original budget and deadline retained. |
| `GET /api/tasks/{id}/export` | Saved Markdown report; explicit unavailable status until a report exists. |
| `GET /api/tasks/{id}/export?format=bundle` | Hash-checked portable inspection JSON; no raw-source/model acquisition. |
| `GET /api/tasks/{id}/trace` | Exact verified saved manifest bytes and hash ETag; read-only, including historical v1 documents. |
| `GET /api/tasks/{id}/reviews` | Owner-scoped, uncached inspection of separate saved scores. Verify bytes/hash/schema/report binding and recomputed scores; return `invalid_review_artifact` (409) on any invalid record. |

Saved review reads admit at most 32 regular score files, 2 MiB per file and 8 MiB in total.
Absent records return an empty list without creating directories; missing/foreign tasks retain the
normal unavailable response. Claim IDs map to exact report text/citations. Overlapping or conflicting
records remain separate; no record is chosen as authoritative or merged into an aggregate. Fixtures
retain their purpose. Hash/score consistency does not authenticate the named reviewer or establish
source support. Original reports, audit inputs and historical evaluation summaries remain unchanged.

Errors use a stable code and bounded safe message. Invalid input/unknown corpus/ID must not expose
SQL, credentials or arbitrary local paths. Distinguish empty/unavailable from internal failure.
Evidence and model text are escaped, never rendered as trusted HTML or instructions. Forms and
controls have labels, keyboard focus and visible loading/error/partial/cancelled states.

## Internal service boundary

The fixed workflow uses the same application-owned search/read services that Investigate will wrap:
`search_papers(query, filters, limit, corpus_id)`, `get_paper(paper_id, corpus_id)`,
`search_passages(paper_ids, query, limit)` and `read_passage(passage_id, corpus_id)`.
`fetch_permitted_text(paper_id)` checks the separate live-mode/source registry policy; absent text in
frozen mode returns `unavailable` without network dispatch. All operations receive trusted task/
owner/ledger context from the host, outside model-selectable arguments.

External source acquisition restricts hosts, DNS destinations, redirects, content type and byte
size. The local Ollama transport is a separate trusted configured adapter, not permission for a
source downloader to access private networks. The selected model receives only packed text/schema;
its output must pass application evidence checks before report publication.

The host creates `evidence-v3` packets. Explicit abstracts inside full-text acquisitions cannot
satisfy non-abstract full-text context; missing supplied context prevents a complete result and
remains visible in valid partial/fallback reports. Historical v2 packets retain their original
validation rules for inspection; new dispatch rejects them with `legacy_evidence_read_only`.
Protocol qualification binds the current packet version; an old stamp cannot admit new packets.
Recorded-run comparison includes that saved version in its controlled conditions. A body passage
or a broad INTRO label alone does not establish semantic methods completeness or claim support.

## Integration acceptance cases

- Unknown/wrong-corpus/unsupplied passage IDs are rejected at the correct boundary.
- Missing full text in frozen mode produces no network request.
- Source-injected instructions cannot select new tools or access a synthetic canary.
- A denied resource reservation produces no dispatch; retries/repairs consume counted allowances.
- Cancelled/expired tasks cannot schedule further work or publish late findings.
- Changed source bytes invalidate the relevant manifest/evidence identity.
- CLI/API read paths do not migrate schemas, acquire sources or invoke models.
