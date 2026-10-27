# Actual-model fixed-workflow smoke — 27 October 2026

T030 exercised the implemented workflow with the existing frozen pilot and qualified local model.
This was one agent-run integration smoke, not a reviewed development evaluation or tuning run.
The user's continuation/approval authorizes execution; it supplies no source/relevance/claim grades.

Query: “Which archived passages describe reproducibility or reporting checklists? Identify the
available evidence and gaps without claiming that a whole paper was reviewed.” The full-text-only
filter was enabled. No development task/label file was supplied and no held-out material was read.

Readiness first: `model-check` confirmed the existing Qwen3 Instruct tag/digest, Ollama 0.40.11 and
protocol qualification with zero inference. An initial sandboxed check could not contact the model;
the explicitly authorized loopback check succeeded. No assets or dependencies were downloaded.

| Observation | Actual result |
| --- | --- |
| Root | `task:cae96e4ba30f4e0a9b0a0edee6f4a02e` |
| Corpus | `corpus:3b7b03c6d4bb188ae4eb13913dd0336a961f6adf9cb7f932f4d4b875706a98ac` |
| Outcome | Partial, no error code; no complete comparison established |
| Stages | Paper search, five passage searches, packing, generation and structural check completed |
| Generated material findings / comparison rows / citations | 0 / 0 / 0 |
| Visible gaps | 5, including missing evaluation/implementation evidence for reporting checklists |
| Usage | 6 tool attempts; 1 model call; 12,650 reported input and 141 output tokens; 0 unresolved reservations |
| Generation stage duration | 49.245 seconds; source retrieval/packing and publication are additional time |
| Root ceilings | Original 12 tool attempts / 10 model calls / 20,000 input / 4,000 output / 120 seconds |
| Repeats / repairs | None; no rerun to obtain a preferred answer |
| Claim precision / human audit | Undefined / 0 audited; no semantic pass inferred from abstention |

Observed model remains `qwen3:4b-instruct-2507-q4_K_M`, digest
`0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`.
Token counting remains a qualified conservative method, not universal exact backend parity.

The report, trace, Markdown and portable bundle are retained locally in
`experiments/fixed-model-smoke-20261027/` (ignored, alongside the immutable journal/CAS run objects).
Saved report SHA-256: `5ba25535f4be8c8257efd1fb71cef3f550aef0fc41f8e3e6e443226f9721a293`.
Manifest SHA-256: `04495853f34ae4f213001ef2d0021ad3fb245efdd32567c3e0182a56382dec89`.
The exact prompt and response hashes, observed model identity, safe stage events, root context and
reconciled usage are present in provenance. Offline bundle inspection succeeded with
`verified_artifact_consistency`, `semantic_review: unreviewed` and original assets required for
raw-source rechecking. This does not establish whether the model's stated gaps are scientifically
correct. Structural citation checks on an empty citation set are not evidence of grounded quality.

T030 completes this software smoke and the corresponding integration part of T023. T013/T023/T028
remain open for source-grounded human review and reviewed quality runs. The 50/5 pilot, development
labels, model/source bytes, dependency lock, acceptance thresholds and release gates are unchanged.
