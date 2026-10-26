# Discover frozen search checkpoint — 26 October 2026

## Agent-run software evidence

Python 3.12.14 and the unchanged committed dependency lock. Standard Ruff lint/format, strict mypy
and pytest checks pass: **100 tests**, including six new search/API cases. Tests cover immutable
freeze/index reuse, literal FTS operators, stable tie order, date/type/full-text filters, registered
IDs, result limits, changed raw/index rejection, request size/unknown fields, read-only empty UI,
shared-DOI grouping without title merging, and the CLI's relative default data directory.
HTTP checks use HTTPX ASGI transport without a live model or external source.

Explicit CLI freeze/index/search also ran against the earlier five-record live metadata cache.
The first search exposed a relative-path URI error; resolving the index path fixed it, and the
relative-directory CLI regression test now passes. Freeze explicitly migrated the local default
store. Doctor/import/read routes remain non-provisioning.

- Corpus: `corpus:1e0866c9313054c82e305a6bb85c835f9071365e40b9466a5a0de454f2fdfe54`.
- Manifest SHA-256: `9d4193b4ce09572c4491cfb415fdd5dc97aeccc5b14863f05950b59b494b72b5`.
- Index SHA-256: `29ae7c20e44d95112725e8d086eceab6f49c31d0623ff0528f9c14f715def3dc`.
- SQLite 3.53.1; profile `lexical-v1`; five papers, three abstracts, eight passages, zero full texts.

The agent started the owned Uvicorn server on loopback port 8002 and exercised the browser:
loaded the collection, searched “machine learning reproducibility”, observed five ranked cards,
and opened the image-classification paper's evidence panel. Two archived passages (abstract and
metadata title) appeared with exact text, hashes, parser and paragraph/field locators. The panel
explicitly distinguishes integrity checks from scientific support. Browser screenshot was saved
to `/tmp/research-discovery-search-evidence.png` for the current session.

## Document approval

The user explicitly approved the constitution and all pending draft documents. Constitution
v1.0.0 is ratified on 2026-10-26; the twelve design criteria record blanket user approval.
Earlier pending-approval notes in historical evidence remain historical, superseded by this action.

## Remaining acceptance work

The five-record snapshot remains unreviewed for scientific relevance. The 50-record/five-text pilot
is not complete; no real licensed full text, model inference, claim-quality audit, labelled-task
assessment or held-out evaluation ran in this checkpoint. This is software/search evidence only.
The source collector and BioC parser exist, but T008/T009 remain open for their actual pilot work.
