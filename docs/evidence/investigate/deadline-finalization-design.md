# T084 offline deadline finalization design

T083 is consumed and rejected. Its original native-injection root deadline is 10:43:14.796967 UTC;
known model usage reconciles at 10:50:58.434070 UTC. Neither this design nor software checks repair,
rerun, relabel or activate that sequence. No new real attempt identity is allocated.

Preserve late reconciliation: spent known/unknown usage must survive expiry and cancellation.
Add final deadline checks after reconciliation in counter/native producers and an opt-in deadline
fence inside their terminal state transaction. A late successful-looking row becomes failed with
its existing usage, original deadline and remaining not_started denominator. No next probe or
phase is scheduled. This adds no default serialized field, migration, checkpoint/schema change,
model instruction, profile, recipe, wire or framework dependency.

Independent explicit scoped qualification readers verify each original owned task and durable
reservation journal: exact producing path/task/owner, original deadline and root ceilings, terminal
probe state, matching known usage, original reservation/identity/reconciliation times within the
root deadline. Native roots must live at the declared per-probe producer directory. Counter roots
use the original counter producer database. Checks never reconstruct or refresh a receipt. Legacy
metadata-only interpretation stays separate; current code identity remains mandatory.

The explicit public activation publisher already qualifies the scoped runner; it rechecks current
qualifications at the last pre-write boundary as well. Passive imports, doctor, historical bundle
verification and availability retain their existing DB/assets-free behavior. No publisher is called
against real data in this task. Current source changes make old scope/code identities stale rather
than repairing their records. Fixed/default support and all baseline/comparison/source/semantic/
human/release gates retain their status.

Controlled tests first reproduce wall-clock jumps after the model/post-identity checks with a
non-advancing monotonic budget clock, including the last counter/native probe. Cover known/unknown
charges, cancellation and no further dispatch, original journal tampering/owner/deadline mismatches,
atomic terminal expiry and explicit publisher revalidation. Existing expectations and protected
labels stay unchanged. Verify related legacy/scoped/admission tests, then freeze source before the
standard suite, refresh the offline wheel/passive installed checks and record actual versions and
source/lock hashes. No model/source request, acquisition, provider/runtime switch, new actual scope,
activation, GitHub workflow, push or release is part of T084.
