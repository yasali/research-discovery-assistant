# T046 final bounded allocation candidate — 1 November 2026

T045 failed after the retained adjacent backend timing group reached 1,024 generation tokens.
The exact error remains unproven. Select one additional internal allocation, `synthesis-2048-v1`,
with 512 research and 2,048 forced synthesis inside the original 4,000 root. Preserve all prior
policies/configuration identities, original final instruction/question/schema/evidence/model and
nine criteria. This is a distinct engineering candidate, not a baseline/comparison acceptance.

Agent engineering forecast from the retained timings: about 52 seconds generation for 2,048 tokens,
plus roughly nine seconds prompt processing and the original first call/metadata, plausibly within
120 seconds. This is not a guarantee, human prediction or scientific result. Existing 90-second
per-call/remaining-root deadlines remain authoritative; do not extend them or the root ceilings.

Generalize only the existing strict permission/property to allow the fixed 2,048 value on exact
finish-only shapes. Default counter permission remains 512; explicit 1,024 does not admit 2,048.
Use the existing selected-limit admission/SDK/context/reservation/unknown/overrun machinery; reserve
512+2,048 before allowing research, stop if final capacity cannot fit, and permit no fallback/retry.
Bind the new name/allocation/instruction to configuration and explicit check result. Old baseline,
compact and 1,024 policies and checkpoint schema remain compatible; T019 is untouched.

Tests precede implementation for accepted output above 1,024, unknown charge at 2,048, overrun
at 2,049, insufficient root capacity, early final reserve, counter permission isolation and wrong
policy reuse. Extend explicit driver fixtures to verify its recorded allocation without accepting
fixtures as model evidence. Run full/installed checks and record
`docs/evidence/investigate/final-allocation.{md,json}` before any separately declared actual trial.
No source/model/profile/lock asset or public gate change. No additional automatic allocation
increases follow this candidate: if it fails, further generation needs independent provider-level
diagnosis or a separately considered direction, rather than an allocation sweep until success.
