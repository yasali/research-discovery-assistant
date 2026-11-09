# Dependency restoration verification

9 November 2026. [Design](../../lock-restoration-design.md); [measured record](lock-restoration.json).

Restored pyproject.toml and uv.lock exactly to a9fb493. All87 non-root resolved package records,
including versions, sources, dependency edges and artifact hashes, are identical before/after.
Only the redundant root LangGraph declaration was removed. LangChain1.4.7 still resolves
LangGraph1.2.18/checkpoint4.3.1. Offline `uv lock --check` resolved88 packages successfully.
Package source remains fb68cd22fe4985a047952baf705fa176d9f37ab256ef212992915c53b8639709;
restored lock is9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7.
The exact native baseline lock/profile/tool/recipe preflight passes without changing its validator.

236 focused source tests passed in355.83 seconds;170 installed-wheel tests passed in18.76 seconds.
Ruff, format (531 files), and mypy (85 source files) pass. The rebuilt wheel's bundled lock and
metadata match; isolated installed imports/help/doctor/missing-store reads/app construction/mode
availability audit observed zero forbidden events and created no data directory. Installed origin
and source/lock identities match the current checkout. Framework versions are recorded exactly.

An initial focused command referenced a nonexistent test filename and collected nothing; the
corrected full selection passed. An initial installed collection lacked the tests-only namespace;
adding only the tests directory (never src) to that isolated interpreter fixed collection, and
the same170 selected cases passed. Both initial logs remain locally preserved. No production
criterion, test input or expectation changed. The prior2917-case exhaustive run retains its own
original5000f58… lock identity; it is not relabeled as a restored-lock run.

Main project/dependency/database/active-proof hashes are unchanged. Prior declarations, the
consumed stopped attempt and all historical baseline/results remain untouched. This checkpoint
made no model calls, acquired no source/assets and activated no mode.

The separately designed once-only declaration is configs/guide-lock-restored-single-run.json,
scope018bcab7f23016a63ae532da29ff5b85d284bccc6b85a815cde115095d69cd6e.
It uses the unchanged operator20fd2949… and original recipe/bounds, exact current source/lock,
fresh attempt identity and current database preimage. Its attempt is unstarted at this commit.
Execution stops at the first unsuccessful phase with no retry/replacement. Activation and
Coordinate depend on genuine success, not this verification or any fixture. Scientific/human,
held-out, fair-comparison and release gates remain separate.
