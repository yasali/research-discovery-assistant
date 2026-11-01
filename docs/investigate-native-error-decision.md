# T048 source-derived native error observation — 1 November 2026

Allocation trials are closed. The pinned provider source independently identifies native error
formats that the observer cannot recognize: its anchored backend marker permits `llama` followed
by whitespace/colon/period but excludes the actual hyphenated `llama-server` name. This is a
software diagnostic gap; it does not establish what any discarded old response contained.

The [native argument assembler](https://github.com/ollama/ollama/blob/v0.40.11/llm/llama_server.go#L2095-L2127)
wraps failed argument decoding with a fixed provider prefix. The
[chat stream wrapper](https://github.com/ollama/ollama/blob/v0.40.11/llm/llama_server.go#L1981-L1987)
has another fixed prefix. Recognise only these two fixed reported-site codes, and allow the exact
hyphenated backend name in the existing bounded lexical framing. Do not accept arbitrary suffixes
of `llama-server`, scan unanchored text or attribute an error to an unseen model/tool output.

For the argument-assembly prefix only, optionally classify `unexpected_eof` when the entire error
fits 256 characters and exactly matches one quoted/escaped function-name slot plus the fixed Go
JSON EOF message. Do not retain or interpret that slot. Any extra/private suffix, malformed quote
or bound overflow suppresses this narrower fault. Existing raw/private delimiter and quoted-value
scrubbing, 256 KiB stream bound, one encoded-object layer and exact forwarding remain intact.

Only `scripts/provider_error_observer.py` changes; application source, budgets, instructions,
schemas, selected allocation, actual gates and qualifications do not. New metadata is v3; old
v1/v2 metadata validates with the new optional field absent. Tests must demonstrate the missing
prefix before implementation, exact code/fault matching, lookalike/bound/suffix rejection, private
canary exclusion and stream/accounting preservation. Run standard/extended mypy checks and an
offline container smoke before recording `docs/evidence/investigate/native-error-observer.{md,json}`.
Any later actual use needs a separately bounded declaration binding this new helper SHA. No
inference, qualification write or allocation increase belongs to this offline checkpoint.
