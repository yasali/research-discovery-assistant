# T041 completion-path audit — 1 November 2026

**Two retained backend timing groups show generation reaching the 512-token limit before the
corresponding HTTP 500 responses.** This supports a truncation hypothesis; the original exact
error and generated output remain unavailable, so truncation/parser failure is not a proven cause.

The bounded new portion of the already owned service log was inspected: byte range 218,407–318,734,
1,246 complete lines. The inspector retained only fixed category counts and anchored numeric
backend timing fields adjacent to chat access records. No raw log/error/model text was retained.
There were no warning/error/exception messages. The two 500 records are at 31 October 22:53:22
and 1 November 15:11:57 in the existing local service log. Their preceding timing groups each
contain 4,079 prompt / 512 generation / 4,591 total backend tokens. The second matches the T039
14:11:35–14:11:58 UTC request interval under Europe/Stockholm time. Successful agent first calls
show 61 generation tokens; render-only requests have no generation timing groups.

This is observational adjacency, not a cryptographic binding of backend task to application
operation. Backend timing counts differ from returned API counters (including cached/special-token
semantics), and the log has no authenticated complete response/model-binding tuple. Do not use
these values to reconcile or erase any unknown application reservation. T037 and T039 retain
8,574/512 and 8,572/512 uncertain charges respectively.

The pinned [native chat implementation](https://github.com/ollama/ollama/blob/v0.40.11/llm/llama_server.go#L2013-L2028)
assembles tool arguments before delivering the final callback. Its
[argument assembly](https://github.com/ollama/ollama/blob/v0.40.11/llm/llama_server.go#L2095-L2127)
rejects incomplete JSON. A length-stopped generated argument can therefore fail before final
metrics reach the outer API. This source-level mechanism is compatible with, but does not identify,
the observed failures. No body was reconstructed, prefix guessed or provider error category added.

No provider request, generation, qualification write, application change or source acquisition
occurred. Pinned provider source was read as engineering documentation. All 502 prior artifacts,
current receipt pointers, frozen comparison parent, package/lock and source assets remain unchanged.
The next justified design is an explicitly selected compact-emission instruction under the same
512-token limit, with schema, evidence/quality guards and original question unchanged. It must
remain separately identified from the frozen baseline and pass software checks before any new
bounded actual trial. T030/T031/T020 and human/scientific/release gates stay open.
