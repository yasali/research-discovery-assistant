# Pilot source review

**Status**: Initial metadata sample collected and searchable; pilot expansion and human source
decisions remain pending. Document approval is recorded separately.
**Scope**: [topic boundaries](../data/topic-scope.md), [configuration](../configs/topic.json).

Current counts: **5 collected metadata records; 0 permission-audited full texts**. Synthetic test
fixtures are excluded. The bounded collection command and source parsers are implemented. This is
the initial inspection sample, before the 50-record/five-full-text pilot is complete.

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
