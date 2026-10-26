# Discover metadata pilot and licensed text import — 26 October 2026

## Agent-run software checks

Ruff lint/format, strict mypy and **104 pytest checks pass** under Python 3.12.14 and the unchanged
lockfile. The importer tests require explicit live selection, bind licences to registered DOI and
metadata versions before dispatch, preserve the original collection, publish a derived snapshot,
reuse completed cached imports, and recover a failed single-text parse from a supplied content hash
without another request. Source inspection verifies originals and orders paragraphs by recorded
offset; it returns at most twenty passages. Source records expose licence, origin and attribution
through a registered-ID API; unknown IDs return safe errors.

The real BioC response initially failed parsing: its exact fixed `BioC.dtd` declaration and article
IDs in a front-matter passage differed from the fixtures. `bioc-v2` discards that specific declaration
without loading it and reads consistent front-matter IDs. All other DTDs, entities and external
resolution remain forbidden. New positive and conflicting-ID/external-DTD regressions pass.
The original failed attempt remains counted. Explicit `--reparse-cached` used the original hash;
it did not send a second request.

## Actual acquisition and import

- OpenAlex metadata collection: 50 records, 42 abstracts, one anonymous request, zero normalization
  issues. Four missing DOIs; all records have dates. The earlier five-record inspection preceded it.
- Metadata raw SHA-256: `a6b2dd7437b1effbcea722f80fcacd4d31471d6e758e69467286a3e9a12ba03f`.
- Imported full text: PMC10791964, DOI `10.1007/s00701-024-05892-8`, 66,174 raw bytes, 108 paragraphs.
- Full-text SHA-256: `c7726483df6fabca1c541fb2bad5a31f45635f5a3296c8589bbdf3531813c080`.
- Current corpus: `corpus:258001c158adbff0f21ec454d1cc70b4ff0db4b145a25993aa0022cfd75a5a88`.
- Corpus manifest SHA-256: `fe10201d7977fbf9971af1187079741ca242f0502384820dc087fea9a08a20a9`.
- Index SHA-256: `cc3b72d7748954225d90d3067c57e256a03f580320f223ca32967b710d5e08fd`.
- Counts: 50 paper records, 42 abstracts, one licensed full text, 200 archived passages.

The agent inspected the [article licence](https://pmc.ncbi.nlm.nih.gov/articles/PMC10791964/) for
CC BY 4.0 and recorded attribution, licence-link and third-party-material conditions in
`configs/fulltext-pilot.json`. BioC is a documented [PMC retrieval API](https://pmc.ncbi.nlm.nih.gov/tools/developers/).
The UI displays all registered authors, title, original source link, permission evidence, extraction
notice, source/version IDs and exact passage provenance. Browser search with “stored full text only”
returns the one imported article; the evidence panel displays permission and archived passages.

A second registered candidate's [publisher rights statement](https://link.springer.com/article/10.1186/s13040-018-0167-7)
was inspected and recorded in `configs/fulltext-picv.json`. Its BioC request returned HTTP 429.
The import is blocked as `rate_limited`, with one counted attempt and zero text acquired; no retry
was hidden or attempted. Four texts remain to reach the five-text pilot. The blocked import is
`collection-2d5bff66bb8f9258e468a616`; it is not published as a usable corpus.

## Scope and remaining review

This is an unreviewed development corpus. Permission/identifier/parser checks are agent evidence;
human relevance, source and semantic claim review remain separate. No model inference, quality
benchmark, learner mastery, protected-label access, push or release occurred. T008's metadata
collection is complete; T009 remains open for its full five-text audit. The importer currently stops
on acquisition failures and uncertain dispatches rather than automatically retrying them.
