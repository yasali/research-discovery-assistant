# T066 actual synthesis-limit description assessment — 2 November 2026

**One sequence completed; agent failed; inference stopped.** The new description candidate passes
counter 5/5, original research 10/10 and supplemental synthesis 3/3. Its one agent check fails with
`agent_invalid_arguments`: a partial finding is proposed without an explicit gaps array, violating
the original incomplete-comparison rule. No retry, repair, trimming, changed expectation or new
candidate follows. Public single and T030/T031/T020 remain blocked/open.

[Machine evidence](synthesis-limits-trial.json) records exact paths, identities, phase outcomes,
usage and logs. The [prepared plan](../../investigate-synthesis-limits-trial-plan.md) remains unchanged.
New exclusive harness commit **d9c0e5dd808ff02fde6f993ce932e026ff3aac88**, SHA-256
`a36ec9ac739b2a2e2d3ab11253901f6d4b91c23d0cf52a57b8f3ecb1f55cdb53`, was tested and committed before
requests. [Preparation evidence](synthesis-limits-execution-harness.md) records 75 new controlled
cases and the initial missing-driver collection failure. Before freeze, **1,179 Python tests pass /
one actual-model test is deselected**, with seven UI checks, Ruff/format and extended mypy (56 files).
No application, dependency, schema, source asset or frozen protocol change occurred in T066.

The [execution declaration](synthesis-limits-execution.json), SHA-256
`d54524f026f7111bc6918832a29c70dd99f4df0ae4b12087138acedd40db9ea4`, binds the prepared plan, driver,
832-pin preservation snapshot, T065 wheel and harness commit. Its committed bytes were rechecked.
A preflight denying network/subprocess/provisioning/write opens and forcing SQLite read-only passes
with zero provider requests and no sequence claim. The existing Ollama 0.40.11 binary was started
on loopback with pruning disabled and output discarded. No download, runtime/provider switch,
warmup or extra live identity probe occurred; live checks were inside admitted phases.

| Phase | Actual outcome | Models | Tools | Input | Output | Unresolved |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Counter | 5/5 pass | 5 | 0 | 14,788 | 70 | 0 |
| Original full research | 10/10 pass | 10 | 9 | 37,492 | 393 | 0 |
| Supplemental forced synthesis | 3/3 pass | 3 | 2 | 3,047 | 203 | 0 |
| Agent | 0/1 pass; original criteria 6/9 | 2 | 1 | 5,826 | 278 | 0 |
| Total | Stopped after failed agent | 20 | 12 | 61,153 | 944 | 0 |

All **99 guarded HTTP attempts return 200**. There is no guard denial, observer failure/truncation
or error-envelope observation. Both fresh native receipts are current and linked to their producing
research result; they qualify only these native behaviors, not the failed agent or a public mode.
The three supplemental finish responses contain respectively one, three and one gaps and no
findings. They meet their original expectations. T061's earlier four-gap response still fails;
its 2/3 receipt and old readiness are neither overwritten nor refreshed. This one passing batch
does not prove general compliance or model quality.

The agent's first request equals T049's initial full-research wire byte-for-byte. It selects the
requested search_passages call, obtains two registered passages, then receives host-forced synthesis
with the new description, one bounded finish tool and the original 2,048-output cap. The second
response is valid native JSON proposing one finding with completeness `partial`, but omits `gaps`.
Both full and bounded argument validators reject it with **incomplete comparison requires explicit
gaps**. This is an application validation rejection after HTTP 200, not a new HTTP-500 observation
or an unresolved dispatch. Final reported usage is 1,966 input / 217 output, retained in the journal.
The three failed original criteria are native_finish, cited_model_report and no_report_error;
known_usage, model_dispatch, model_selected_research, supplied_passages, partial_scope and
bundle_verified pass. No criterion or missing-gap rule was relaxed.

The deterministic published report is partial with `insufficient` completeness, two inspectable
source citations, zero model findings and `agent_invalid_arguments`. The rejected proposed claim
was not published or semantically accepted. Citation/source identity checks cannot establish that
claim's factual support. The distinction between a schema-exposed optional/default gaps field and
the original conditional validity rule needs a separate read-only assessment before any correction.

Source and installed-T065-wheel passive verification pass across **15 roots**: counter, thirteen
native roots and one agent. Exact counter/native wires, source manifests/passages, usage journals,
assessments, current receipt linkage, initial agent wire, saved observation/bundle/report hashes and
original criteria are checked with network/provisioning denied and SQLite read-only. The first
verifier attempt incorrectly required a fresh export to equal saved bytes despite its new
`captured_at`. Inspection confirms that is the only differing field. The corrected verifier checks
the original saved canonical bytes/hash/report exactly, then compares the fresh export excluding
only that capture timestamp. Neither saved artifact nor actual acceptance criterion changes. Both
initial/corrected verifier hashes and the correction are recorded in machine evidence.

Sequence result SHA-256 is `0bf13153569eadedf463afe8a08ceb4565859c1be265ef08374188725c2b30e8` under
`experiments/synthesis-finish-variants/abc80a6d3929760a3dbbbef023c05516ba323ed1f8dfb9ef07db474ce3357287/trial-sequences/5631d614e149d97b3031cae211984ce0cdca4dd43693e76e24a05b6eb872ac16/`.
The exact declaration, prepared plan, driver, observer, prior pointers and preservation pins are
archived there. All **832 prior pins** match, and 138 new candidate artifact files are separately
hashed. T049's failed bundle/one unresolved charge/12,434 known input remain intact. All fifteen
T019 slots stay unstarted, all eight human learning rows stay Pending and no source/semantic/human
or release acceptance is supplied. No GitHub workflow, push or release occurred.

The trial-owned service PID 78710 was stopped after this sequence; OS inspection confirms no
listener on port 11434. No provider logs were retained/read. Further generation is stopped. The next
bounded work is an offline assessment of explicit gaps under partial/insufficient finish validity,
preserving these failed results and original contracts before any proposed change or new trial.
