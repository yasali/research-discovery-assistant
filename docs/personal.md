# Saved preferences, feedback and report retention

Remember/Improve provides explicit local controls beside the existing research modes. Nothing is
saved or applied automatically. Preferences, feedback and run state have different stores and
lifecycles. The application assigns the local owner; public inputs cannot choose an owner, model,
provider, permission, root allowance or output path.

## Save, preview and apply

Four preference kinds are supported: an exact topic, publication-year range, full-text-only flag
and standard/concise presentation. A save/edit/delete/purge is explicit. Versioned owner-qualified
records live in data/personal/preferences.sqlite3; reads of an absent store create nothing.

Open Saved preferences in the UI, choose exact records and request a preview. Explicit draft fields
take precedence over selected current preference versions, which take precedence over native
defaults. An explicit null clears a year bound; false clears a full-text requirement. An empty
question is rejected. The preview shows exact native request values, each origin and a binding
hash. Editing the form invalidates it. Applying selected preferences does not imply saving edits.

Admission resolves those same selected versions again while holding a write transaction through
native task creation. An edited/deleted/purged or stale reference cannot create a task. The task's
immutable request and a separate attribution companion record what was admitted. Changing a
preference later affects future explicit previews; it cannot rewrite historical requests.
Single/Coordinate still require their own current proofs. Presentation changes spacing only;
claims, qualifiers, gaps, citations, units and denominators remain present.

```sh
research-discovery-assistant personal preferences list
research-discovery-assistant personal preferences save --input preference.json
research-discovery-assistant personal preview --input draft.json
research-discovery-assistant personal run --input submission.json
research-discovery-assistant personal context --task TASK_ID
```

Inputs are strict JSON objects; use each command's --help and the
[API/input contracts](../specs/004-remember-improve/contracts/interfaces.md) for exact envelopes.
The run submission contains the exact draft and returned preview hash. CLI output is JSON on stdout.
No command infers a preference from task history or feedback text.

## Feedback and development drafts

Load the owned report's claim occurrences and their cited sources. Select a specific occurrence,
its source references and a bounded note, then explicitly submit. The server binds the original
report, manifest, corpus, exact occurrence and registered source/paper/version/hash. Notes and
client-selected IDs cannot substitute for source reads. Exact idempotent retries return the first
immutable submission; the same key with different content is rejected.

Feedback starts unreviewed and unverified. An explicit local review appends a versioned event:
needs_more_evidence, rejected or accepted_for_development. It records local attribution without
claiming expertise, human review or semantic correctness. Only an accepted current review permits
an explicit separate versioned development draft and export. A later rejection blocks new exports;
existing immutable exports retain their original review basis. Exports embed the submission,
review and draft together. They remain development_only/draft_unapproved.

```sh
research-discovery-assistant personal claims --task TASK_ID
research-discovery-assistant personal feedback list
research-discovery-assistant personal feedback submit --input feedback.json
research-discovery-assistant personal feedback review --input review.json
research-discovery-assistant personal feedback draft --input draft-request.json
research-discovery-assistant personal drafts export --draft DRAFT_ID --version VERSION
```

Feedback has its own data/personal/feedback.sqlite3. It cannot train a model, edit a report/source,
change benchmark labels or grant scientific/held-out/release acceptance. Dependent original runs
are pinned before feedback/draft publication so their source basis cannot be deleted meanwhile.

## Delete eligible report artifacts

New supported public tasks receive a trusted eligibility companion. Missing, old, internal,
qualification, evaluation and protected records default protected. Only an owned terminal eligible
run with no execution holder or protection pin can have its known report/checkpoint payloads
removed. A durable pending notice precedes deletion; an interrupted deletion needs an explicit
retry. Unexpected, symlinked, hard-linked or unrecognized files are refused rather than recursively
removed. The execution-lock inode is preserved through races.

```sh
research-discovery-assistant personal retention --task TASK_ID
research-discovery-assistant personal delete-artifacts --task TASK_ID
```

Deletion preserves the original task request and its saved values, root status/times/hashes,
reservations, events, retention/attribution notices and lock. Feedback, sources, model assets,
separate exports, backups and already-open responses are outside this deletion. The UI displays
this boundary. Historical preference values in an admitted request are not erased by deleting the
preference. Tombstoned payloads cannot be recreated by late checkpoint/report publication; status
metadata remains readable.

## Verification and limits

Strict records preserve thirteen existing native/Coordinate schema fingerprints. Checks cover
independent-process preference/admission and feedback races, owner isolation, immutable source
binding, pinned retention, interrupted deletion, native routing and UI actions. Browser inspection
used a separate synthetic preview; it did not save, review, delete or run research in the user's
main app. See [control evidence](evidence/personal/controls.md),
[storage](evidence/personal/storage.md), [retention](evidence/personal/retention.md) and
[feedback](evidence/personal/feedback.md). Final package-wide verification is recorded separately.
Human learning and scientific/source judgements remain separate in the
[learning record](learning/personal.md).
