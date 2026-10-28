# Feature Specification: Discover research with inspectable evidence

**Feature Branch**: Not created; proposed name `codex/discover-research`.

**Feature Directory**: `specs/001-discover-research` (implemented fixed baseline; active engineering is now Investigate).

**Created**: 2026-10-26

**Status**: Approved by the user on 2026-10-26. Implementation in progress; software, source
and research acceptance are tracked separately in tasks and evidence records.

**Input**: Implement the Research Discovery Assistant guide using spec-driven development. This
first feature establishes Discover; adaptive research and coordinated workers follow separately.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Find relevant papers and inspect access (Priority: P1)

A local researcher asks a question, chooses the frozen corpus and filters, and receives a ranked
reading list with a concrete selection reason and truthful source-access labels.

**Why this priority**: Useful discovery and source inspection must exist before generated analysis.

**Independent Test**: Import a controlled corpus, search it and inspect each returned source without
using a model or contacting an external service.

**Acceptance Scenarios**:

1. **Given** a frozen corpus with relevant and irrelevant papers, **When** a question is searched,
   **Then** up to ten candidates appear in deterministic rank order with matching-source reasons.
2. **Given** a record with an abstract and unavailable full text, **When** it appears in results,
   **Then** its abstract is visible and it is never labelled as full text read.
3. **Given** no matching evidence, **When** the user searches, **Then** an explicit empty result
   appears with corpus/scope context and no invented paper.

### User Story 2 - Compare papers using supplied passages (Priority: P1)

A researcher requests a comparison of up to five selected papers and can inspect the exact
supporting passage for each material claim.

**Why this priority**: The first baseline must demonstrate grounded comparison and honest limits.

**Independent Test**: Run the fixed workflow on controlled evidence using a clearly labelled test
model; inspect a real-model run separately before claiming model quality.

**Acceptance Scenarios**:

1. **Given** relevant methods/results passages, **When** a comparison completes, **Then** it separates
   methods, datasets/populations, splits, metrics, results, uncertainty and limitations, with
   citations to passages actually supplied to the producing model call.
2. **Given** only an abstract for a methods question, **When** comparison is requested, **Then**
   abstract-derived claims are explicitly labelled and missing methods evidence is disclosed.
3. **Given** an unknown, altered, wrong-version or unsupplied passage citation, **When** validation
   runs, **Then** the invalid output is rejected and a visible failure or valid partial result is
   returned. No automatic semantic validation is claimed.
4. **Given** differing datasets or experimental conditions, **When** metrics are compared, **Then**
   results preserve their conditions/units and may be labelled not directly comparable.

### User Story 3 - Reproduce and evaluate a bounded run (Priority: P2)

A researcher inspects status and resource use, cancels a task, exports a report and reproduces the
run from its recorded source/model/configuration bundle.

**Why this priority**: The baseline must support fair later agent comparisons from its first release.

**Independent Test**: Execute the CLI/API against a frozen fixture, inspect the saved manifest,
cancel a delayed operation and replay recovery without acquiring new sources or resetting usage.

**Acceptance Scenarios**:

1. **Given** a run, **When** it terminates, **Then** status, usage, errors, trace ID and source/model/
   prompt/configuration identities are saved, including empty, failed and cancelled outcomes.
2. **Given** insufficient capacity for model synthesis, **When** finishing, **Then** the application
   returns collected evidence and explicit gaps through a deterministic partial report.
3. **Given** cancellation during a model call, **When** a late response arrives, **Then** no new work
   is scheduled, the response is excluded from the cancelled report, and consumed usage is retained.

### Edge Cases

- Missing DOI/abstract; duplicate source records; suspected versions without sufficient merge evidence.
- Malformed responses, revoked/unrecorded full-text permission, unsupported sources and parser failures.
- External instructions embedded in source passages; unknown source IDs and untrusted request URLs.
- Empty queries, oversized input, unsupported filters, out-of-scope questions and missing sections.
- Invalid structured model output, fabricated citations, token accounting uncertainty and timeouts.
- Rate limits and retries, crash with unresolved reservations, incompatible recovery configurations.
- Scripts discovering an unrelated ancestor Git repository rather than the project root.

## Requirements *(mandatory)*

### Functional Requirements

- **DSC-001**: Record topic boundaries, inclusion/exclusion criteria and date cutoff. Pilot 50
  metadata records/five permission-cleared full texts before expanding toward 300/30; shortages
  and scope changes MUST be recorded before freezing evaluation.
- **DSC-002**: Preserve raw collection input separately from normalized records, with credential-free
  acquisition parameters, origin, date and hash. Record full-text licence evidence, version, parser
  identity and section coverage. Never infer redistribution rights from a metadata link.
- **DSC-003**: Give papers, versions and passages stable identities. Normalize DOI while retaining
  original values. Merge only with identifier/version evidence; do not inflate independent support
  with repeated versions or secondary retellings.
- **DSC-004**: Search the selected immutable local snapshot using a deterministic lexical baseline.
  Rank papers and passages separately; return at most ten candidate papers and compare at most five.
  Citation popularity MUST NOT serve as a truth score.
- **DSC-005**: Show metadata, abstract availability, stored full text and actually used passages
  distinctly. Preserve honest section/paragraph or page/span locators without invented page numbers.
- **DSC-006**: Validate question, corpus and scope; execute fixed search/retrieve/pack/generate/
  validate/report stages. Only selected bounded excerpts and source references enter synthesis.
  The control path MUST remain predetermined in Discover.
- **DSC-007**: Return structured comparison dimensions, qualifiers, gaps, disagreements or
  incomparability, with material claims citing supplied evidence. Validate citation membership,
  source hash/version and evidence-level labels. Model knowledge MUST NOT fill unavailable evidence.
- **DSC-008**: Accept registered IDs through source services and reject arbitrary fetch URLs. Frozen
  runs MUST NOT fetch missing text; live acquisition is separately selected and permission-checked.
  Reject private/loopback destinations for external source acquisition, unsafe redirects, excess
  size and content-type violations; parse XML without external resolution.
- **DSC-009**: Enforce one durable task budget: proposed ceilings of 12 tool attempts, 10 model calls,
  20,000 cumulative input tokens, 4,000 cumulative output tokens and 120 active seconds. Count failed
  executions and retries; allow at most one eligible transient retry within remaining limits.
  Reserve synthesis capacity, use deterministic partial output if it cannot fit, and explicitly
  label conservative token estimates rather than claiming exact caps without tokenizer parity.
- **DSC-010**: Persist task state, evidence references and reservations. Expose queued/running/
  waiting-for-tool/synthesizing/completed/partial/failed/cancelled states with legal transitions.
  Cancellation stops new dispatch and excludes late results. Crash recovery preserves usage and
  deadline; incompatible versions or expired deadlines produce a clear restart-required/partial
  outcome. Cancelled runs are never silently resumed.
- **DSC-011**: Provide local UI controls for question, filters, source inspection, comparison,
  progress, cancellation and Markdown export. Inputs MUST have labels, keyboard access and visible
  loading/empty/partial/error states. Evidence text MUST be escaped when displayed.
- **DSC-012**: Save a portable run manifest with code/lock/corpus/source/parser/index/model/settings/
  prompt/schema/workflow identities, task/split hash, time, usage, errors, results and trace ID.
  Exports include corpus date and provenance. Never log credentials or private model reasoning.
- **DSC-013**: Provide the guide's Discover CLI commands with `--help`, validated arguments and
  machine-readable outcomes. Commands for later milestones MUST report unavailable until implemented.
- **DSC-014**: Establish task labels and the development rubric before model tuning. Separate 15
  development tasks from 15 held-out tasks by question/subtopic, keep held-out material outside normal
  agent context and save every evaluation outcome. Measure ranking, task success, supported claims,
  citation validity, evidence honesty, gaps, resources and failures; do not count an empty claim set
  as perfect supported-claim quality.
- **DSC-015**: Run contract, integrity, budget, cancellation, recovery and source-injection checks
  with labelled fixtures; run actual adapter/model smoke separately. Do not equate fixture passes
  with scientific quality. Manually audit declared claim samples and report denominators.

### Key Entities *(include if feature involves data)*

- **PaperRecord**: local/provider/DOI/version identity, bibliographic fields and source availability.
- **Passage**: exact text, source type, paper/version, locator, hash and parser identity.
- **CorpusManifest**: scope, source permissions/hashes, parser/index versions and snapshot date.
- **ResearchRequest / ResearchReport**: question, scope, corpus, mode, owner and limits; findings,
  comparison rows, citations, limitations, completeness and provenance.
- **ToolResult / EvidenceItem**: typed outcome; claim candidate, supplied passage references and qualifiers.
- **Task / BudgetLedger / RunManifest**: durable execution identity/state, reservations and observed usage;
  reproducible configuration and recorded outcomes.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **DSC-SC-001**: Every emitted citation resolves to the correct source version and to exact evidence
  supplied to its producing component; all fixture violations are rejected.
- **DSC-SC-002**: No controlled missing-source case falsely claims full-text access or manufactures a
  methods/results conclusion from metadata; unsupported cases have an inspectable limitation.
- **DSC-SC-003**: All declared deterministic budget, cancellation, integrity and recovery checks pass;
  denied dispatch never occurs and restarted tasks preserve consumed resources.
- **DSC-SC-004**: The pilot's actual metadata/full-text counts, permissions, relevance review and parser
  coverage are recorded honestly, even if the target cannot be reached.
- **DSC-SC-005**: At least 90% of manually audited material claims are supported, with numerator,
  denominator, sampled runs and task completion reported. A fabricated core conclusion fails that
  task. This is an acceptance target, not a result already achieved.
- **DSC-SC-006**: A clean local run can search, inspect a citation, export its provenance and exercise
  cancellation using the runbook. Any skipped real-model or external-review check remains visible.

## Assumptions

- Use the guide's default narrow topic: reproducibility/evaluation of machine-learning studies.
- Operate locally for a single user; production authentication and broad internet research are outside
  Discover. Adaptive agents, workers and preference memory belong to later features.
- Reuse the existing local Ollama candidate after a research-specific compatibility check; neither
  inference readiness nor final benchmark suitability is assumed from earlier projects.
- Treat resource ceilings as initial measured constraints, revisable before benchmark freeze and then
  held constant across modes. No paid provider or model download is required by this specification.
- Human source/claim judgements and learning explanations remain pending until actually performed.

## Clarifications

### Session 2026-10-26

No new blocking product question was found. Topic, local deployment, initial sizes, fixed-first
workflow and model-reuse default are supplied by the guide. Unknown exact dependency pins and
model capability are implementation validation tasks, not guessed product facts. The next required
decision is review of this scope and its first bounded implementation task.
