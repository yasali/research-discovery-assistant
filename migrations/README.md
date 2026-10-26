# Schema migrations

Executable Alembic assets are packaged under `src/research_assistant/migrations/` so an installed
wheel can migrate without depending on the caller's checkout or working directory. Revisions use
explicit immutable table definitions, rather than importing changing application metadata.

Only the explicit `research_assistant.storage.migrate(path)` operation creates storage or applies
revisions. Normal Store construction and reads never provision or migrate a database. The CLI
migration interface will arrive with the operational commands; doctor never invokes migration.
