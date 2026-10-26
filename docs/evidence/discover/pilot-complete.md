# Discover technical pilot — 26 October 2026

## Outcome and software evidence

The explicit pilot selection contains **50 metadata records, 42 abstracts, five permission-checked
full texts and 713 archived passages**. It is an unreviewed development snapshot, not a semantic
benchmark or scientific acceptance result. All five texts have DOI/version checks, original-byte
hashes, licence evidence and paragraph/section inspection. No model inference ran.

Ruff lint/format, strict mypy and **111 deterministic tests pass**. New checks cover counted retry,
Retry-After enforcement, a single retry ceiling, concurrent import exclusion, completed-cache reuse,
metadata-only rights routes, licence identity/missingness, ALI licence references, forged receipts,
explicit immutable cohort selection, original parent-byte preservation, and replay of older
published receipts without rewriting their bytes. Tests were observed
failing at their new boundaries before implementation. The dependency lock is unchanged.

The importer records attempts before dispatch and has a nonblocking OS advisory lock per import.
Locks release on process exit; uncertain in-flight receipts still block dispatch. `--retry-failed`
allows one explicit transient retry and preserves spent attempts. A recorded future Retry-After
blocks it. Legacy receipts have no stored header; explicit recovery only accepts known transient
codes. Ordinary repeated commands remain cache reads. A partial published collection stays immutable.

## Bounded candidate replacement and lineage

The first 50-record query contained reproducing-kernel mathematics and several candidates without
supported reusable full-text rights. Two bounded supplementary queries inspected five metadata
candidates each, within the same topic and cutoff. Thus acquisition inspected 60 candidate rows
across the three main query snapshots (including a repeated provider ID); the selected pilot stays
at 50. The earlier five-record inspection is a separate historical sample.

`configs/pilot-curation.json` selects 48 original candidates plus two reporting-study alternatives.
It excludes `openalex:W2125085449` and `openalex:W2061734050`, whose reproducing-kernel mathematics
is outside the intended topic. The reporting protocol and reporting-quality study are in scope for
ML study reporting/evaluation. Three other reporting candidates and the unused healthcare-query
candidates remain outside the pilot. This is agent curation; no human relevance review is implied.

`curate-pilot` copies only verified raw objects and records selected IDs, parent hashes, rationale
and unselected IDs. It permits at most fifty records. It performs no network, inference or DB
migration. Parent collections are preserved. The generated lineage is in
`data/raw/collection-130b8e5d9ad89d7ee624c8c7/curation.json` (ignored source data).

Current collection: `collection-130b8e5d9ad89d7ee624c8c7`.
Current corpus: `corpus:3b7b03c6d4bb188ae4eb13913dd0336a961f6adf9cb7f932f4d4b875706a98ac`.
Corpus hash: `6e9855136435eb2c39064767bb886135576178be668b8a8e33342cfdbde15f2a`.
Index hash: `129bec6f11dce4119c84686667a2b574c59d45375bc073a5a94ff6dd6ef3dd72`.

## Five-text parser and permission audit

All five licences are CC BY 4.0. Attribution stays in registered authors/title/DOI metadata, and
permission records retain licence links and extraction notices. No images, attachments or external
supplement files were acquired; captions and supplement notices present in BioC remain text.

| Article / registered paper | Original source hash | Bytes / paragraphs | Inspected coverage and limitation |
| --- | --- | --- | --- |
| [PICV](https://link.springer.com/article/10.1186/s13040-018-0167-7), `W2807111212` / PMC5907739 | `f0567d6a6906a4618d4949a301e8c974a997a61141f550a2c17345b48bdee8d7` | 73,579 / 96 | METHODS paragraph `PMC5907739:9121` and RESULTS `PMC5907739:16671`; original simulation/partition discussion is present. Tables/captions are extracted text, not a claim of preserved table structure. |
| [TRIPOD/PROBAST development protocol](https://doi.org/10.1136/bmjopen-2020-048008), `W3180959755` / PMC8273461 | `536bd8d5b1e365520bbd153a39545aeadde13517ce90480fc5afe867b4ccdf5e` | 56,322 / 123 | METHODS `PMC8273461:11254` describes planned guideline-development stages. It is a protocol; do not describe it as completed intervention results. |
| [Leakage and reproducibility](https://doi.org/10.1016/j.patter.2023.100804), `W4385576721` / PMC10499856 | `55c0d87169cf70d30d4a5aa963bc88af1878efb619f5201cf515e7922087ba03` | 127,198 / 209 | INTRO `PMC10499856:2950` and RESULTS `PMC10499856:9178` inspected. References and supplement notices remain distinct coarse source categories. |
| [Reproducible/interpretable medical ML review](https://pmc.ncbi.nlm.nih.gov/articles/PMC10791964/), `W4390906064` / PMC10791964 | `c7726483df6fabca1c541fb2bad5a31f45635f5a3296c8589bbdf3531813c080` | 66,174 / 108 | INTRO `PMC10791964:2005` inspected. Review article; no Methods section is invented. |
| [Reporting-quality bibliometric study](https://doi.org/10.7759/cureus.97176), `W4416328760` / PMC12627258 | `290559bb0a2b7ffe1620a502724940d920964d5e76d26214b20b4dc4a83f6da1` | 44,481 / 85 | Original “Materials and methods” at `PMC12627258:3864`, followed by design/search text at `PMC12627258:3919`. BioC labels these INTRO; coarse categories alone cannot establish section absence. |

`bioc-v2` preserves exact text and original offsets but does not reconstruct nested section
hierarchies or table cells. The evidence workflow must describe omitted supplied context rather
than infer that a whole article lacks methods from one coarse category. These parser limitations
are retained for the Discover acceptance/convergence review.

The first three licences were inspected against article/publisher statements or original metadata;
new reporting permissions were inspected through the documented [PMC OAI front-matter format](https://pmc.ncbi.nlm.nih.gov/tools/oai/).
`inspect-rights` accepts registered paper/PMC IDs and only `GetRecord` / `pmc_fm`; it cannot select
full-text output. Safe XML parsing rejects DTDs/entities and body content. Licence-less or unsupported
records yield `not_permitted` without permission. Current JATS uses ALI `license_ref` as well as
linked licence text; parser `pmc-rights-v2` handles both and includes its version in cache identity.

PMC9131851 and PMC12862614 returned no supported licence and their full texts were not acquired.
Their original rights metadata and outcomes are retained. An initial older rights parse missed an
ALI reference; its cached outcome is preserved, and the versioned parser's later explicit check
records the supported CC BY result rather than rewriting that prior analysis.

Two actual BioC requests initially returned HTTP 429 (PICV and reporting-quality study). Each
succeeded on one explicit counted retry; the latter's stored retry deadline had passed. No hidden
retry, changed source permission, proxy route or raised attempt ceiling was used.

## Remaining gates

T009's technical five-text audit is complete. Human relevance/source/semantic review, reviewed
15-task development labels, actual-model compatibility, comparison workflow and final acceptance
remain outstanding. No held-out material was inspected, no learner mastery was recorded, and no
push or release occurred. The 300/30 expansion remains later work after pilot review.
