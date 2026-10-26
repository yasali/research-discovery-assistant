# Pilot source review

**Status**: Technical 50-record/five-text pilot selected and searchable. Agent source/parser
checks are recorded; human relevance and semantic decisions remain pending.
**Scope**: [topic boundaries](../data/topic-scope.md), [configuration](../configs/topic.json).

Current counts: **50 selected metadata records, 42 abstracts and five permission-checked full texts**. Synthetic test
fixtures are excluded. The bounded collection command and source parsers are implemented. This is
the development pilot collection; the technical five-full-text target is complete.

## Initial live metadata sample

One anonymous request returned five records, with no normalization issues. Raw response SHA-256:
`3f02911bc65f3417e444d302af841125e93eb73601b381f0db354cf3fc8b5519`.
Local checkpoint: `data/raw/collection-bf407630f98303bfeffed1b1/collection.json` (ignored raw data).

| OpenAlex ID | Title | Access observed |
| --- | --- | --- |
| W3108226083 | ReproducedPapers.org: Openly Teaching and Structuring Machine Learning Reproducibility | Metadata; no abstract returned. |
| W4320151392 | Strengthening Machine Learning Reproducibility for Image Classification | Metadata and abstract. |
| W7161706840 | MLReplicate: Benchmarking Autonomous Research Systems for Machine Learning Reproducibility | Metadata and abstract. |
| W7214453335 | Mammography Radiomics and Machine Learning Reproducibility Dataset | Metadata; no abstract returned. |
| W7170632957 | Machine-Learning Reproducibility Package for the Cultural Stations Survey | Metadata and abstract. |

The agent inspected identifiers, dates, DOI normalization, title and access fields. This is not
full-paper reading or human scientific review. Dataset/package candidates require a relevance
decision before inclusion in the final evaluation corpus; keyword matching alone is insufficient.
No candidate is labelled as stored/read full text, and no licence audit is inferred from a DOI.

## Source documentation check — 26 October 2026

- [OpenAlex authentication](https://help.openalex.org/api/authentication/) allows basic queries
  without a key; verified keys are required for cursor pagination beyond the first page. Use the
  documented bearer header when a key is supplied, keeping it out of request URLs and artifacts.
  Current documented page size is at most 100 records. Start with five inspection candidates;
  the adapter and initial five-record response inspection are complete.
- [OpenAlex access/pricing](https://help.openalex.org/access/pricing/) distinguishes free data
  from service usage. Acquisition must stop on allowance exhaustion; this project requires no
  purchased credits.
- [PMC BioC API](https://www.ncbi.nlm.nih.gov/research/bionlp/APIs/BioC-PMC/) documents structured
  XML/JSON by registered PMC/PubMed ID. Availability in BioC does not establish this project's
  per-article permission record; inspect actual licensing and original identifiers before import.

The documentation check itself retrieved service documentation. A separate later collection
retrieved the five metadata records above; no licensed article bytes have yet been imported.

## Required record for each inspected source

| Field | Record |
| --- | --- |
| Paper/provider/version identity | Exact IDs; original DOI and normalization outcome; version-group evidence if present. |
| Relevance decision | Included/excluded/review-needed, reviewer/date and concrete reason against the topic boundary. |
| Source access | Metadata, abstract, stored full text and exact passages used, separately. |
| Full-text rights | Actual licence, evidence location/excerpt, attribution and permitted acquisition route. |
| Source origin | Credential-free URL, request parameters without credentials, acquisition date and raw hash/byte count. |
| Parsing | Parser/version, section coverage and honest paragraph/page/span locators. |
| Missingness | Missing DOI/date/abstract, unavailable full text, unusable sections, duplicate/version concerns. |
| Inspection evidence | Source check and parser/passages actually inspected; no implied review of unread sections. |

Inspect five discovery records before pagination/expansion. For each of the five pilot full texts,
inspect the permission and the original supporting sections. Preserve raw and normalized input
separately. Stop collection on exhausted allowance or a non-retryable policy failure; source
unavailability cannot expand tool permissions. Do not freeze benchmark conclusions before the
corpus/relevance/permission decisions have been recorded.

## Frozen development snapshot

Corpus `corpus:1e0866c9313054c82e305a6bb85c835f9071365e40b9466a5a0de454f2fdfe54`
contains five records, three abstracts and eight archived passages. It is a development snapshot,
not the reviewed pilot or final benchmark. Freeze and index used only the existing cached bytes.
The UI labels it unreviewed and distinguishes metadata/abstract availability from absent full text.

## Metadata pilot and first licensed text — 26 October 2026

The bounded 50-record collection completed in one anonymous request with zero normalization issues.
Checkpoint: `data/raw/collection-3bbbd645ea866bd48b11e5f3/collection.json`.
Original response SHA-256: `a6b2dd7437b1effbcea722f80fcacd4d31471d6e758e69467286a3e9a12ba03f`.
It contains 42 abstracts; four records lack DOI and none lack publication date. Types include
16 articles, 11 conference papers, 11 preprints, four datasets, three book chapters, three software
records, one other record and one report. These counts do not substitute for relevance review.

The agent inspected the [original licence statement for PMC10791964](https://pmc.ncbi.nlm.nih.gov/articles/PMC10791964/)
and recorded CC BY 4.0 with attribution and third-party-material exceptions in
`configs/fulltext-pilot.json`. BioC bytes were acquired via its documented API, then checked against
DOI `10.1007/s00701-024-05892-8` and the registered OpenAlex metadata version. The parser stored
108 paragraphs, preserving offsets; source coverage is TITLE, ABSTRACT, INTRO, CONCL, ACK_FUND,
COMP_INT and REF. This is a review article; no Methods section is invented. Images and supplements
were not acquired. Metadata retains authors/title/DOI attribution; source records retain licence
and evidence. Raw bytes are unchanged; BioC extracts paragraph text into locators.

The resulting development corpus is
`corpus:258001c158adbff0f21ec454d1cc70b4ff0db4b145a25993aa0022cfd75a5a88`:
50 metadata records, 42 abstracts, one full text and 200 passages. Agent permission/parser checks
are recorded; human scientific review and claim support remain unassessed.

The [PICV publisher rights statement](https://link.springer.com/article/10.1186/s13040-018-0167-7)
was also checked for CC BY 4.0 and recorded in `configs/fulltext-picv.json`. Its BioC request returned
HTTP 429 and the import stopped, recording `rate_limited`. It is not counted as acquired or read.
Four more usable licensed texts are needed; acquisition does not expand permissions on failure.

## Current technical pilot

The completed [technical audit and lineage](evidence/discover/pilot-complete.md) supersede the
shortage above. The current selected collection has 50 metadata records, 42 abstracts and five
permission-checked full texts (713 passages). The prior failure outcomes are retained as history.
Two bounded supplementary five-candidate queries supported replacement selection; the selected
pilot remains fifty, with explicit exclusions and parent hashes. Human scientific/relevance review
is still pending. Full-text source hashes, paragraph samples and coarse-section limitations are
recorded in that evidence document.
