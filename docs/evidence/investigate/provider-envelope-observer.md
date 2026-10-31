# T036 bounded backend-envelope observer — 31 October 2026

Engineering checkpoint only. `scripts/provider_error_observer.py` is a passive diagnostic helper,
separate from normal application imports/CLI/API and portable traces. The application package,
model request/response contracts, root budgets, wire bytes, qualification loaders, source policy
and public single gate are unchanged. No provider request, qualification refresh or source
acquisition occurred in this offline checkpoint.

The observer wraps an existing unconsumed asynchronous response stream for error statuses only.
It reads nothing eagerly, forwards the same chunk bytes with backpressure, preserves headers/status
and closes the original stream. Collection is bounded to 256 KiB, cleared at completion/interruption
and never retained as an error-body hash or raw payload. Original cancellation/read errors still
propagate; diagnostic inspection failures cannot turn an available response into a new transport
failure or change known/unknown accounting. Diagnostic records and active buffers are bounded.

Records contain only enum node shapes and allowed field-name presence, an unknown-field count,
fixed message-node paths, absent/matching/different model flag, a boolean status-code match,
allowlisted structured error types and three anchored backend exception identifiers. Strings are
considered only at declared error/message locations; private message-content/thinking fields are
never traversed. Only 256 characters of eligible backend framing are considered. Quoted values
and raw/private suffixes are discarded; only a sorted unique set from a fixed vocabulary survives.
The word set loses order and is a lexical observation, not proof of root cause or a permission
signal. Unknown words, identifiers, model tag values, headers, error suffixes and hashes do not
appear in records. Counters remain solely the normal adapter's responsibility.

Tests cover lazy/exact forwarding, close/backpressure, double wrapping, observer failure, oversized
and malformed/nonfinite/duplicate JSON, ineligible headers, early closure/read interruption, bounded
record storage, nested/string/missing errors, wrong-model flags, private-canary exclusion and passive
imports. The unchanged normal adapter retains known counters independently when the observer is
present, including unknown output reservations and SDK error shielding.

All 38 new cases and 750 default Python tests pass (one actual-model case deselected); Ruff
lint/format and mypy over the fifty package modules plus this script pass. Seven UI fixtures and
JavaScript syntax pass. The helper passed a controlled smoke in the existing read-only/no-network
512-MiB container with no application directory provisioning. The already installed package/image
has the exact unchanged application hash; this repository-only helper is pinned separately and is
not silently included in the product's inference flow.

Application SHA-256: `c0d0626968c93515596267bd557360dfcf7ba49949f16d18a1b84d0cad93e5f1`.
Observer SHA-256: `1408543e5793ff6d4fa7162798d95fa9e117c359974dcd2c2d97d4cc726ef1b3`.
Lock and all 479 pinned prior artifacts/current active receipts remain unchanged. No model/provider
switch, asset download, dependency change, migration, workflow, push, comparison or release occurred.
Actual-agent acceptance, the actual comparison and human/source/semantic reviews remain open.

Any actual use must bind this helper hash and the unchanged package/lock/protocol, preserve old
unknown usage and separately declare its limited sequence. Existing native qualification can be
reused only if the existing full loader verifies it against a newly passed counter receipt, matching
identity, unchanged package/profile/policy and its immutable ten-probe result. Validation is not a
new native execution and cannot erase its prior recorded cost or failures.
