# T037 backend-envelope observation — 31 October 2026

**Declared diagnostic completed; actual-agent acceptance failed (0/1).** The observer preserved
response delivery and confirmed that the HTTP 500 body is a valid object with one known field,
`error`, whose value is a string. There are no other fields, model identity, structured error type
or status code in the envelope. No current backend-framing marker or exact exception identifier
matched; no terms were emitted. This is not evidence of a particular provider cause.

The [bounded plan](../../investigate-provider-envelope-plan.md) executed one counter batch (5/5),
validated/reused the current native receipt through the full existing loader, then executed one
fresh original-budget agent task. No native probe batch was rerun. The old native ten-call usage
remains recorded in its original immutable result, not reset or counted as new work.

New usage: seven model reservations/chat dispatch attempts, one tool, **29,576 input / 645 output**
reported/reserved tokens, one unresolved reservation and 34 guarded loopback HTTP requests.
Six chats returned successfully; the final chat returned 500. Actual consumption of that failed
request is unknown and remains charged at **8,574 input / 512 output**. Counter usage was
17,142 input / 72 output; the agent used 12,434 input / 573 output. Its verified claim-free partial
retains two original passage citations, with no material-claim, task-success or semantic pass.

The separate observer retained only enum/field-shape metadata. Raw error text, values, hashes,
headers, private channels and source prompts were not added to application/public traces. Observer
inspection did not fail/truncate and did not change token trust, HTTP status/body/chunks or error
shielding. The original application package remains at its unchanged hash. Source/package bundle
verification preserves the new uncertain reservation and all previous failed roots.

Both old active receipts were archived byte-identically. The native receipt is unchanged and
478 other prior pinned files remain intact; only the explicitly refreshed/invalidated counter
pointer changed. No model/provider/runtime switch, asset download, source acquisition, application
migration, warmup, workflow, comparison, push or release occurred. Public single stays disabled;
T030 actual acceptance and T031/T020 remain open. All human learning/prediction/source-review fields
remain independent.

Inference stopped as declared. The observed opaque scalar justifies offline checks for other
safe representations, including exact standard-library exception labels and a JSON-encoded error
object. It does not justify changing a prompt/schema/budget, stripping SDK IDs or another unchanged
trial to select a pass. Machine evidence pins all phase/observer/driver/result hashes.
