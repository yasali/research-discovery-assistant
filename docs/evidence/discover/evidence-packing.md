# Discover supplied-evidence checkpoint — 26 October 2026

T014/T015 are implemented as offline library services. Ruff lint/format, strict mypy and **117 tests
pass**. Six new contract cases cover the complete request/schema count, trusted exact citations,
unknown/unsupplied/wrong-version references, cross-call membership, corpus identity changes,
whole-passage omission, a large skipped passage followed by a smaller retained one, altered wire
payload rejection, abstract/full-text labels and incomplete methods context.

The model-facing schema excludes host task/trace IDs, citation URLs and locators. The host builds
citations only from the producing packet and registered source records. A known passage elsewhere
in the same corpus is insufficient. Packet identity includes the corpus hash and complete wire
hash. Validation returns `structural_only: true`; it cannot establish semantic support.

Packing counts the whole serialized request: instructions, question, paper metadata, exact source
text and provenance, omissions, schema and generation options. It alternates papers while retaining
per-paper retrieval order, omits whole passages without truncation and records missing supplied
full text. The context window remains 24,000 across packing capacities; output reservation is bounded
separately. Runtime/model compatibility is not inferred from these values.

The default count is labelled `utf8_bytes_plus_512`, a conservative development estimate. It is
**not qualified tokenizer/backend parity**. A real transport must qualify token accounting and
verify model identity separately before claims of enforced actual-model token limits. No model
inference or model-quality evaluation occurred here.

An offline check used the real immutable pilot and verified Store readers. It retrieved three
candidate passages for each of five full-text papers. Of fifteen candidates, twelve fit and three
were omitted. Complete input estimate: **19,478 / 20,000**; output reservation: **4,000**; no model
calls. Prompt hash: `c46ac6e3184f72fee80bd338266191fc04d3b088e64dfaf0b0a36fef327cb1bb`.
This demonstrates packing/source membership, not claim support or measured inference performance.

Fifteen task proposals and three smoke scenarios are prepared in `evals/dev.jsonl` and
`evals/smoke.jsonl`, with the rubric and evaluation plan. Relevance grades are agent proposals;
reviewer fields remain null. T013's human task/label review is still outstanding, and no protected
held-out questions or final labels were inspected or created. Offline implementation can continue;
unreviewed labels do not authorize tuning or constitute a scientific acceptance pass.
