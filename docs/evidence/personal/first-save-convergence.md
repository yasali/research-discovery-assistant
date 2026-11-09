# Personal first-save convergence correction

The initial broad run at package49f2742480bfe94b17f7dece128746681aeb01dc79e9f09f9c511404fbcdf802
finished with2897 passed,2 failed and1 actual-model case deselected in3234.62 seconds. One failure
was a legacy Fixed API test stub missing the new optional admission callback. Forwarding the
callback preserved its zero-model limit and added retention-eligibility assertions; all23 Fixed
workflow tests then passed. Production API authority was not relaxed.

The other failure was real: eight simultaneous first preference saves could see the two-link
publication window and correctly reject it as an unsafe hard link. Deterministic tests paused
publication after linking and reproduced failure for both a reader and another writer. A third
test reproduced a rollback journal disappearing between exists/lstat checks. Before correction,
three tests failed and the independent-process first-save case passed. The initial import-name
error in the new test harness is retained separately; it was corrected before observing these
three behavioral failures.

Spec Kit convergence reviewed14 functional requirements,6 software success criteria,14 acceptance
scenarios,9 design decisions and5 constitutional principles. It appended one HIGH partial finding
as feature004 T009, without rewriting prior tasks or acceptance criteria. No extension hooks were
registered. Implementation resumes under the existing user authorization.

The corrected shared personal-storage lifecycle uses an exclusive lease on the existing parent
directory inode during complete-schema publication and shared leases during inspection and SQLite
transactions. Publication still uses no-replace hard-link/temporary unlink, with the strict single-
link check unchanged. Readers wait until the publisher has removed its temporary link. The lease
creates no sidecar and is bounded to10 seconds; missing-store reads do not create directories,
files or databases. Database close/rollback occurs before shared lease release. Existing schema,
owner, inode, symlink/hard-link, size and WAL/SHM protections are preserved. A vanished rollback
journal is now handled through one lstat with FileNotFoundError, while unsafe present companions
remain rejected. No database repair, migration or unlink/recreation is added.

All40 focused storage/feedback/thread/process cases passed in32.27 seconds, including the four
new deterministic publication/journal/process cases. A rebuilt installed wheel passed159 selected
checks in29.06 seconds, including these races and the personal/native controls. Its actual imported
origin and source/lock hashes match the corrected package. A denied-IO passive audit again recorded
zero socket/subprocess/SQLite/mkdir events and no data directory. Ruff, formatting527 files,
mypy85 source files and all28 NodeUI cases pass.

Current application package is
fb68cd22fe4985a047952baf705fa176d9f37ab256ef212992915c53b8639709;
lock5000f58dbf2bff2ebdbc81256d2b112e522dc51b6915d03972ad60e27dfe388d is unchanged.
Exhaustive current default coverage passed all2917 tests in four disjoint file batches over115
files, with an authenticated fixed source/lock/test-file manifest and complete XML case equality.
The final software checkpoint records528/650/827/912 passes with zero failures or skips. No actual model/live-source case is selected.

The earlier exact Single declaration remains byte-preserved and unstarted; its old package is
stale after this correction. It cannot authorize a new run. A separately frozen current declaration
will follow software verification. Main source, database, assets and active Single proof remain
preserved. Historical failures are not promoted, and no inference, download, provider switch,
scientific/human approval, workflow, push or release occurred during this correction.
