# Private policy protocol producer

The checkout operator executes the T107 private packets with the existing local model adapter
and durable budget ledger. It is limited to two public, host-authored synthetic protocol cases.
It does not run a research calibration, change the application/default prompt, or accept research.

Each fresh case root runs control then candidate, requesting 2048 output tokens each. Both calls
share the original 120-second, 20,000-input, 4,000-output ledger. The second reservation requires
known settled first-call usage and sufficient remaining capacity. A control using 1953 output
blocks a further 2048 reservation; nothing enlarges the allowance or silently changes allocation.
There are at most four model calls across two roots, zero source tools, and no retry or resume.

The positive public fixture must produce a cited metadata finding containing “7 widgets” and a
missing-uncertainty gap, without comparison rows or disagreements. The empty-passage fixture
must return insufficient with gaps and zero claims/citations. Both stages must meet each case's
fixed criterion. These are protocol checks, not general semantic/model-quality or source review.

The declaration binds the user instruction, fresh invocation, exact code chain, app/lock, settings,
model identity/profile, fixtures and policy. Execution creates a new directory under
`data/qualifications/fixed-policy-protocol/<declaration scope>/` and one private journal. Existing
namespaces are consumed, including after failure or a crash. Historical and central databases
are not modified. Model identity is observed before each chat and tags rechecked afterward;
frozen inputs and the original owned root/reservation are checked before every request.

Safe observations retain public content, completion fields, wire hash, identity, reported usage
and bounded error codes. Private reasoning and provider diagnostic prose are excluded. Known
charges remain recorded on errors or late/cancelled completion; unknown charges retain reserved
allowance and block further work. Failed criteria stop later stages and roots without replacement.

The passive check opens no journal or network connection:

```sh
uv run --locked --no-sync python -B scripts/fixed_policy_qualification.py check \
  --declaration configs/fixed-policy-protocol-run.json
```

Explicit execution is a separate action after the software/declaration checkpoint:

```sh
uv run --locked --no-sync python -B scripts/fixed_policy_qualification.py execute \
  --declaration configs/fixed-policy-protocol-run.json
```

The independent `audit` command rebuilds packets and criteria, opens existing SQLite with
`query_only=ON`, and verifies the original task/event/reservation inventory, ownership, clocks,
identities, known settled counters and safe observations. It requires all four calls to pass.
Failed results remain inspectable but cannot issue a proof. The typed actual proof requires actual
provenance and has no research execution authority. Fixtures, dictionaries, native receipts and
old policy contracts do not become qualification or research grants. Research execution still
needs its own policy qualification linkage, source judgement and bounded declaration.

[Design](fixed-policy-qualification-design.md).
