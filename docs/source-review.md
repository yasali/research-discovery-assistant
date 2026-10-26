# Pilot source review

**Status**: Review structure ready; collection and human source decisions pending.
**Scope**: [topic boundaries](../data/topic-scope.md), [configuration](../configs/topic.json).

Current counts: **0 collected metadata records; 0 permission-audited full texts**. Synthetic test
fixtures are excluded from these counts. The collection command/source adapters are not implemented
yet; current external API access and permitted full-text routes must be verified before acquisition.

## Source documentation check — 26 October 2026

- [OpenAlex authentication](https://help.openalex.org/api/authentication/) allows basic queries
  without a key; verified keys are required for cursor pagination beyond the first page. Use the
  documented bearer header when a key is supplied, keeping it out of request URLs and artifacts.
  Current documented page size is at most 100 records. Start with five inspection candidates;
  adapter implementation and actual API response inspection are still pending.
- [OpenAlex access/pricing](https://help.openalex.org/access/pricing/) distinguishes free data
  from service usage. Acquisition must stop on allowance exhaustion; this project requires no
  purchased credits.
- [PMC BioC API](https://www.ncbi.nlm.nih.gov/research/bionlp/APIs/BioC-PMC/) documents structured
  XML/JSON by registered PMC/PubMed ID. Availability in BioC does not establish this project's
  per-article permission record; inspect actual licensing and original identifiers before import.

This check retrieved service documentation, not research records or licensed article bytes.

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
