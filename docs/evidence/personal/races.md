# Preference admission races

MEM-T004, 9 November 2026. Eight controlled tests pass in 8.80 seconds. Spawned independent processes attempt edit, delete and owner purge while native admission holds the preference write lock; mutation completes after the original root commits. In the reverse ordering, stale previews create neither a task nor a run directory. Original requests, ceilings, context references and DB inode remain unchanged. Explicitly typing a deleted topic remains valid while an omitted topic has no default.

No application change was needed beyond T003. Ruff and format pass; the unchanged application passed T003 mypy and 169 selected personal/native regressions. Existing unavailable-mode checks remain closed. No model/source IO, human/source/learning acceptance or benchmark change is claimed. See races.json for hashes.
