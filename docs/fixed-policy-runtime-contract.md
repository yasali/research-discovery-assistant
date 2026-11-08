# Versioned private Fixed policy contract

The private contract now has separate policy-binding, runtime-identity, packet and pair schemas.
It adds no dispatcher, model client, task creation or generation authority. Application source,
default Fixed packets, agent/native wires and old qualifications remain unchanged.

## Source and identity boundary

A verified captured context is rebuilt with an explicit fresh producer shared by the new pair.
The preview uses `task:fixed-policy-contract-preview:policy-report`. This is a labelled non-executing example,
not a claimed root, nonce or replacement attempt. Question, selected papers, passage/order,
source/index scope, schema/model/options and 2048 allocation remain unchanged. Only
`messages.0.content` differs between this freshly bound control and candidate.

The new identity binds source bundle/packet/request/corpus, current app/lock/runtime code,
settings/profile/policy/model and both original creation/deadline times. Root/context/owner,
workflow, source, profile/method, packet/hash and counter drift fail closed. Captured producer/root
replay is rejected. Default PackedEvidence rejects both private envelopes and the unwrapped
candidate wire; no old validator is weakened, patched or subclassed.

## Sequential original budget

The pair forecasts control then candidate, with at most two model calls and the unchanged root
12-tool/10-model/20,000-input/4,000-output/120-second/10-second-tool ceilings. It never reserves
4,096 output up front or widens the 4,000 limit. Each wire still requests 2,048 output. The next
stage requires settled known control usage and matching control hash, with no cancellation,
late/reset clock, wrong stage/replay, unknown charge or exceeded remaining capacity.

| Settled control output | Candidate allocation | Fits original output ceiling |
| --- | --- | --- |
| 1,952 | 2,048 | Yes, exactly 4,000 |
| 1,953 | 2,048 | No; stop without shrinking or retrying |
| 2,048 | 2,048 | No; stop without widening the root |

Fresh-preview input estimates are 4113 control/4169 candidate. These
remain local conservative schema-guard estimates, not actual provider usage or qualification.
The preview clock is an explicitly relative 2000-01-01 example, not today's root authority.
Admission outputs always set `dispatch_authorized=false` and `ledger_reservation_performed=false`.
A caller-supplied snapshot is not an atomic ledger reservation or proof of a completed model call.

## Qualification and execution remain closed

`require_execution` rejects absent, legacy, fixture and dictionary passed/approved markers.
No old Fixed/agent/native receipt grants this policy authority. A future dedicated bridge must
verify policy-specific qualification and source-review/execution records, re-read the actual
owned ledger and original clock, atomically reserve before IO, preserve known/unknown charges and
safe public observations, and stop on failure. There is no such bridge or execution path here.
An uncited control is only an observation; this contract does not make T104 or any preparation
trial pass, and supplies no scientific/source/human/learning acceptance.

## Reproduce a passive contract preview

```sh
uv run --locked --no-sync python -B scripts/fixed_policy_runtime_contract.py \
  --basis experiments/investigate-fixed-policy-proposal/20261108-v1/basis.json \
  --sha256 b2f720ab423a5096700621418ec70bf7509216da228db1add93e27481b4b9091
```

Source and isolated installed previews agree under zero write/DB/network/process/model guards.
All previous pins and database bytes remain intact. No root is persisted and no attempt is
claimed. No acquisition, provider switch, public activation, comparison, workflow, push or
release occurs. [Checks and artifact hashes](evidence/investigate/fixed-policy-runtime-contract.md).
