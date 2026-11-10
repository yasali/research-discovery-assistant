# Supported native-binding correction verification

10 November 2026. [Design](../../coordinate-native-binding-correction.md),
[measurements and exact logs](native-binding-correction.json).

The original actual case stays failed and its follower unstarted. The corrected history validator
requires the exact approved public Single binding on every actual call. Controlled fixtures may
retain legacy absence. Mixed/missing/alternate bindings remain rejected; all original private
history, model/wire, native SDK, identity, source and ledger checks remain mandatory.

Observed before:3 failed/4 passed on valid controlled contract fixtures. After:89 affected source
tests passed in95.23 seconds and89 installed-wheel tests passed in88.27 seconds. Ruff/format and
mypy pass. Rebuilt wheel source/lock identity matches, with installed passive checks observing zero
forbidden events or data-directory creation. Source isce7ec2ec…; lock stays9a3b277….

The first test draft used a native binding with the fixture's legacy counter-profile estimate;
SavedCall correctly rejected that inconsistent fixture. The controlled fixture was corrected to
carry a matching profile hash, then the original implementation was tested again: the same three
behavioral failures occurred. Expectations and production SavedCall validation are unchanged.
All initial logs remain preserved.

Query-only offline reconstruction of the original terminal worker now resolves two citations and
produces a valid derived packet. Original database/qualification-result bytes remain identical;
no generation, execution, recovery or publication occurred. This demonstrates the software fix;
it does not turn the historical failed case into qualification or scientific acceptance.

Offline dispatch-cost measurement on the prior installed source found full runner qualification
at2.58 seconds and full Single proof verification at1.16 seconds. Token-count memoization alone
saved little (2.22→2.07 seconds), so it was not implemented. Profiling identified repeated static
framework schema generation instead. A controlled immutable-schema cache pilot reduced runner
qualification to1.05 seconds while retaining every qualification call/result and all IO guards.
This motivates a separate bounded static-definition efficiency checkpoint before fresh actual
qualification; no passed flag, model prompt, response, judgement or authority is cached.
