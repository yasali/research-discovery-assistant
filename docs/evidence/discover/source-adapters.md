# Source adapter checkpoint

26 October 2026; agent-executed software checks and the explicitly bounded public metadata sample.

- **94 tests pass**; strict mypy and Ruff pass.
- Fixed HTTPS service routes resolve to public addresses and pin the connection IP while preserving
  TLS hostname verification. No environment proxies, implicit redirects or hidden retries.
- Status/content-type/encoding/size/deadline checks reject unsupported responses. Bearer credentials
  stay out of URLs/cache; credential-echo responses are rejected.
- OpenAlex normalization preserves raw hashes, IDs/DOIs, missingness and exact reconstructed abstracts.
  Stored/read full text is never inferred from metadata availability.
- Cursor checkpoints retain charged attempt counts; unknown crash attempts require explicit retry.
  Completed caches are reused without network; `Retry-After` survives a command restart.
- BioC parsing disables DTD/entities/network resolution, checks article identity and retains exact
  text/paragraph offsets. An explicit permitted-licence record is required; live licence audits and
  the full import workflow remain unfinished.
- Live sample command: `research-discovery-assistant collect --config configs/topic.json --limit 5
  --json`, with `OPENALEX_API_KEY` unset. One request, five normalized records, zero issues, three
  abstracts, zero stored full texts. Raw files are ignored; see [source review](../../source-review.md).

The 50-record/five-full-text pilot, human relevance decisions and scientific claim audit are still
pending. These checks do not establish research quality, source coverage or measured model behavior.
