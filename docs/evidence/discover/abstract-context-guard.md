# Abstract-only context guard — 27 October 2026

T037 fixes a structural context error: an explicitly located abstract inside a full-text
acquisition previously counted as supplied full-text context. A complete response could therefore
pass that context check even when no non-abstract passage had been supplied.

New host-created packets use `evidence-v3`. An explicit `ABSTRACT` paragraph, case-insensitively,
does not satisfy the non-abstract full-text context check. The host sends the missing-context gap
in the counted model prompt and rejects a complete response with `incomplete_context`. Valid partial
abstract claims retain their full-text acquisition provenance, exact locator/text hash and disclosed
gap. If a body passage is omitted by the packing budget, it cannot erase the gap. Fallback reports
now retain the host packet's specific context gaps alongside the synthesis error.

This rule does not infer missing methods from a broad `INTRO` label, prove that supplied body text
contains methods, or certify claim support. Source membership, evidence-level and version/hash
checks remain in force. The selected model, model-facing output schema and system instruction were
unchanged. No scientific judgement, corpus expansion or development-baseline rerun is inferred.

## Compatibility and controlled comparisons

Historical `evidence-v2` packets still validate with their original wire and gap rules. A synthetic
v2 packet was frozen before implementation; its SHA-256 is
`0901f0727248d6b612ab85280836ed3f1ec635a1a1252933af50fe5defb92b08`. Tests reject simply relabelling
its abstract-only packet v3. All 15 historical development bundles and 127 review-packet file hashes
still verify; all five originally rejected structured responses remain rejected. Reports, approval
scores, resource ledgers and the original evaluation summary were not rewritten.

New model dispatch rejects legacy packets before any reservation or provider traffic. Old v2
qualification does not admit v3 packets. `model-check` reports the current packet version and was
observed unqualified before requalification and qualified afterward, with zero inference calls.
Recorded-run comparison now includes the actual saved packet version in its controlled conditions;
v2 and v3 contexts cannot be presented as identical conditions. Existing comparisons with no packet
continue to expose that absence explicitly, without a model-quality claim.

## Separate actual-model protocol check

`model-smoke --qualify` ran two public synthetic probes under one isolated journal, using the existing
Qwen model, tokenizer profile and Ollama 0.40.11. Both returned the required insufficient/no-claim
protocol shape. The derived qualification stamp is v3; its previous v2 bytes were preserved by hash
under ignored `experiments/model-qualification-history/`. Original model/tokenizer/source assets,
profile and `uv.lock` were unchanged.

| Public probe | Guarded input reserve | Reported input / output | Duration | Result |
| --- | --- | --- | --- | --- |
| ASCII | 1,735 | 669 / 27 | 12.04 s | Passed |
| Unicode, quotes and literal control-marker data | 1,780 | 714 / 48 | 1.94 s | Passed |

Shared usage: **2 model calls, 1,383 input tokens, 75 output tokens, 0 unresolved reservations**;
no retries or source-tool calls. Original root ceilings were 2 model calls, 20,000 input tokens,
256 output tokens and 120 seconds. The journal is deliberately `partial` with `protocol_probe_only`,
not a successful research task. Counter exactness remains false, and no research-quality or latency
improvement is claimed. Raw local record:
`experiments/model-smoke/30f13db0b4114cf4ac2203c01a1f2548/result.json`.
The [verification receipt](abstract-context-guard.json) binds the run, qualification, original
summary/lock and fixture hashes; protocol-time and final checkpoint code hashes are distinguished.

## Agent-run software checks

Before their fixes, three context cases, two admission cases, one fallback disclosure case and
three comparison-control cases failed at their intended boundaries. Tests now cover abstract-only
complete rejection, partial citation provenance, broad INTRO/body handling, budget omission,
frozen v2 compatibility, version relabelling, pre-dispatch denial, old qualification rejection,
visible fallback gaps and packet-policy comparison controls.

Locked Ruff lint/format, strict mypy (33 modules), **220 Python tests** (one actual-model test
deselected), JavaScript syntax, three isolated Node rendering checks and Git whitespace checks pass.
The two live probes above are separate from that software suite. No browser check was repeated;
the existing skipped new-panel visual/keyboard check remains recorded. Human learning and the
remaining source/pool/task/claim acceptance obligations remain open in T013/T023/T028.
