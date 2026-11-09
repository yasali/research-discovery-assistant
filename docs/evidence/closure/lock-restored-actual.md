# Restored-lock sequence stopped before generation

9 November 2026. [Dependency correction and verification](lock-restoration.md) is complete and
committed in6adb984 together with the exact prospective declaration. The original baseline,
recipe, model, expectations, validator and once-only operator are unchanged. The earlier consumed
baseline-mismatch outcome remains preserved under its original scope.

The separately designed scope018bcab7f23016a63ae532da29ff5b85d284bccc6b85a815cde115095d69cd6e
executed once at20:32:38–20:32:39 UTC (21:32 Stockholm). The first counter probe failed with
model_transport_error during GET http://127.0.0.1:11434/api/version. The HTTP attempt returned
no status. There were zero chat/generation requests, no retries, and no counter qualification.
A separate read-only version request confirmed connection refusal. Ollama's executable exists
locally, but this sequence did not start it, acquire assets or change providers.

Counter denominator: zero passed, one failed, four unstarted. The original owned counter root
has one settled retryable_error reservation: model_calls1 charged, zero actual input/output,
zero tool attempts and zero unresolved charges. That charge is preserved despite zero observed
generation dispatches. The reservation reconciled before the original120-second deadline,
but lacks an observed model identity/time; the full counter deadline/observation gate is false.
Do not interpret its failed state as a model-quality measurement.

Native research, native synthesis and agent phases are unstarted. Both dependent Coordinate
cases and data-only publication remain unstarted; there is no Single or Coordinate activation.
The attempt is consumed and must not be resumed or automatically replaced. Starting a service
or attempting a later qualification requires a separately explicit operational decision and
prospective bounded declaration, preserving this failure.

The unchanged full-sequence auditor refused with trial_usage_unknown_or_overrun because its
generation-based accounting check cannot equate one charged preflight attempt with zero chats.
That refusal is retained. An independent stopped-sequence audit reconstructed the exact producer,
scope, original owned task, reservation hashes/usage, original deadline, metadata request and
all unstarted namespaces through query-only journal access. It made no network/inference/process
calls, observed zero denied events, and verified the central database plus main dependency/
database/active-proof hashes unchanged. This audit records a failure, not a complete qualification.

[Exact measured audit and log hashes](lock-restored-actual.json). Original declaration, result,
counter producer, full-auditor refusal and independent audit remain locally under
experiments/lock-restoration/20261109-v1 and the declared qualification namespace.
Software is verified (236 focused source,170 installed tests plus static/passivity checks);
actual mode activation is incomplete. Fixed remains default. Scientific/source, human learning,
held-out, fair-comparison and release acceptance remain separate. No workflow, push or release.
