# T095 stopped native qualification assessment

**Native qualification did not pass.** One explicitly declared invocation of frozen operator
`97a016e79b77e7c66e35d87b95ea0189c60a2a4d` stopped at its first counter probe with
`model_transport_error`. It did not complete model identity inspection and never reached the
chat-dispatch branch in the unchanged producer. The post-failure listener inspection reported
no listening TCP socket on the configured `127.0.0.1:11434`, consistent with unavailable local
model service. No service was started and no request was retried.

Invocation: `bf8990fa508e300ee38722d99304757f`.
Declaration: `7c6a16bcdbca1964b1025f66e640795ccbb147a98eb502fbdc0256b6ba03fdaf`.
Operator: `6af5a71e2d2ed313c0a7d2398612e316b93ac60e3b46205609861b9e843d31fa`.
Application/lock remain `de40b96b23d0963b311e73bcf04fae41ca0d345aa52a282ee8a796cf0ce74024` / `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.

The original ledger retains **one model attempt, zero reported input/output tokens, zero tool
attempts and zero unresolved usage**. An attempt count is not a claim that one chat was sent.
The reservation is settled `fatal_error`; no model identity or observation timestamp was recorded.
Original claim/phase/root identities, owner/context, creation/reservation/reconciliation ordering
and reconciliation before every applicable original deadline were verified through query-only
connections. No deadline or budget was reset. Original journal/intent/file hashes are retained.

The baseline counter phase failed with zero completed probes. Its research and synthesis phases,
and all three variant phases, remain **unstarted**. No variant scope, public model observation,
qualification evidence or final native references were emitted. No trial, comparison, public
Single activation, old-proof refresh, source acquisition, model/provider change, download, warmup,
repair or replacement occurred. Source and isolated installed checks reject this consumed invocation
before any network, database, subprocess or file-writing effect. There is no resume path.

All 2,296 prior artifact pins and every frozen operator/declaration/test/plan hash still match.
Old failures, unknown charges, model/source assets and research/human/release gates remain intact.
Actual local endpoint metadata inspection was attempted; controlled fixture tests are not relabelled
as actual qualification. T094's software checks remain separate from this failed operational gate.
Missing independent human prediction/source/cache inputs remain null. No workflow, push or release.

T095 records this one assessment and its enforced stop, not completion of current native readiness.
T096/T097 cannot proceed. The next qualification requires the existing local endpoint to be
available plus a separate fresh concrete declaration/authority; neither this consumed scope nor
its original deadline may be refreshed, replayed or copied. No automatic new attempt follows.
[Exact outcome and hashes](prospective-native-qualification.json).
