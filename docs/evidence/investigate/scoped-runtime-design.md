# T080 runtime binding contract — 3 November 2026

T079 is committed as 501eb64. T080 binds the declared qualification scope to runtime configuration,
durable recovery and portable provenance, with no public enablement or model/source request.

Use single-scoped-v1 as a new value in the existing workflow_version field for scoped roots. Keep
single-v1 and its configuration/provenance bytes unchanged when scope is absent. A scoped root
requires scope metadata; a legacy root rejects that metadata. The version marker prevents scope
metadata absence from silently selecting legacy validation. No request mode or typed field is added.

For scoped roots, normalize trusted settings/data paths, compute the base configuration hash and
bind it with the exact scope hash. Save scope body/hash and base configuration hash in the existing
free host_runtime dictionary. Passive verification compares scope code/lock/model/profile with the
recorded producing provenance, never current qualification, model assets or a running provider.

Keep SavedCall, InvestigationResult and InvestigationCheckpoint schemas unchanged, including the
d2a173b6… checkpoint hash. Do not add scope defaults or dummy model calls. Before the first dispatch,
checkpoint publication writes a separate immutable per-task readiness declaration with task/owner,
scope and base configuration identity. Repeated saves may reuse identical bytes; a different or
corrupt declaration rejects. Empty checkpoints remain scope-bound through their original task's
configuration/root hash and declaration. No database schema migration is selected.

Recovery requires the original declaration, owner, code/configuration, limits, deadline and ledger;
it cannot substitute the current active scope. Terminal durable output remains readable without
refreshing readiness. Public saved reads recognize the scoped version while public creation and
execution gates stay closed. Genuine activation and public factory selection remain T081 work.

Recorded before implementation; [completion evidence](scoped-runtime.md) supplies actual software
checks. This contract does not claim actual-model readiness or public acceptance.
