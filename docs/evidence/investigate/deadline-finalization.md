# T084 offline deadline repair — 4 November 2026

**The repair is verified in software. Actual current readiness remains unproven.** The
[T083 assessment](scoped-qualification-trial.md) stays consumed and rejected, including its original
passed flags, late native journal, subsequent diagnostic agent and all charges. No new real scope,
nonce, model/source request, qualification or activation is created in this task.

Application source is now **fc2a983109940977b6ddd4197a8b669ee8b95371093319e7f17522ca97ff80a1**;
lock 9a3b277e… is unchanged. The [design](deadline-finalization-design.md) preserves reconciliation
of late known/unknown usage and prevents that accounting from becoming successful qualification:

- Counter/native producers check original remaining time after durable reconciliation, including
  final probes. Expiry fails the row and stops further probes; semantic/tool errors remain visible
  when an expiry also occurs. Cancellation and uncertain consumption remain conservative.
- Successful probe termination checks the original deadline inside its state transaction. Failure
  preserves the original task/deadline and charged operations; it cannot silently transition partial.
- Explicit scoped qualification readers independently check the original producing task/owner,
  profile, terminal state, known usage, model identity and reservation/observation/settlement times.
  Native roots must match their declared per-probe directories and task IDs. Missing/damaged/late
  journals cannot be replaced by rehashed passed flags or copied metadata.
- Explicit activation publication requalifies at the last pre-write boundary. Passive availability,
  historical metadata, imports and doctor retain their existing database/assets/provisioning-free
  behavior. This task calls no real activation publisher.

The real T083 native-injection model reservation still reconciles at 10:50:58.434070 UTC after its
unchanged 10:43:14.796967 UTC deadline. The repaired verifier rejects that exact saved journal
without replay. It finds the preceding counter and research journals within their original limits;
this temporal audit does not make their old code-bound scope current. New code makes T083's old
96f68f67… scope stale. No old timestamp, flag, receipt, pointer or known/unknown charge is edited.

| Software verification | Result |
| --- | --- |
| Frozen full Python suite | 1,991 passed; one actual-model test deselected |
| New controlled deadline/publication cases | 20 passed |
| Related scoped/admission cases | 19 passed |
| Installed wheel, source imports excluded | 244 passed |
| UI controls | Seven passed |
| Ruff / format / extended mypy | Passed / 336 files / 66 files |
| Offline read-only non-root container | Passed; zero attempted side effects |

New cases first reproduce the missed finalization with a wall-clock jump and a non-advancing budget
monotonic clock. They cover first/last counter and synthesis probes, native stop behavior, atomic
terminal expiry, original journal/owner/deadline/identity/usage damage, missing databases,
cancellation/unknown charges and publication-time journal changes. These are controlled software
checks, not model-quality or scientific evidence. Existing expectations and protected material are
unchanged. Development test failures/import-setup failures remain in the local evidence directory;
final verification passes without relaxing the deadline or accounting assertions.

The rebuilt offline wheel is e62a393473022be80490fa6545b1630e678458d98ac2d9e09e802b05288a4c60.
Its application/resources/configuration/lock bytes match the frozen source. A separate materialized
installation keeps prior environments intact; an import guard confirms the installed package origin.
The bounded cached arm64 container is
sha256:bdff0116bff792d30f93dc96432a2d78b1d5c397939af914b525eb85c7289271. Its network is disabled,
root filesystem is read-only, user is non-root and CPU/memory/process/capability limits are applied.
The same passive verifier reports zero database access, model-asset loads, provider/source requests,
subprocess/provisioning effects and writes in both installed and container checks. No image is pulled
or pushed and no legacy migration smoke is retried.

All original checkpoint/record schemas (checkpoint d2a173b6…), recipe f0933cd6…, required-gap
binding/profile, original model/configuration/plans, research/synthesis assessment syntax trees and
counter wire identities are unchanged. No serialized field, migration, framework or dependency
upgrade is added. The frozen T083 harness remains exactly 86334e01… at its original commit 1569d30.
All **1,701 preservation pins** and six preimages (four application modules plus README/task
snapshots) match. The five old actual live bundles/journals still match except capture time,
including T043/T049's unresolved charges.

The owned idle preview now serves repaired source at loopback port 8002, PID 58127. Three passive
GETs confirm the page, fixed default/single blocked and diagnostic-owner 404 isolation; no task or
model work starts. Its immutable startup snapshot is recorded separately from the live log.
The [machine evidence](deadline-finalization.json) pins source/installed/container identities,
software logs, wheel, historical preservation, original counterexample rejection and preview checks.

T084 is complete. T085 requires a separately reviewable/authorized fresh declaration, corrected
current-code qualification and a new tested/frozen/committed exclusive harness before any later
provider IO. No replacement nonce or sequence follows automatically. Original T030 baseline and
T020/T031 comparison gates stay open; fifteen comparison slots remain not_started and eight human
learning rows remain Pending. Source/semantic/research/release acceptance is not inferred. No
model/source acquisition, provider/runtime switch, real activation, GitHub workflow, push or release
occurs.
