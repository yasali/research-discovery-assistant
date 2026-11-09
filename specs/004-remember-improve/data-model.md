# Personal data model

- PreferenceValue: discriminated topic(≤1600 exact nonblank), publication_dates(1000–9999 or null,
  ordered), full_text_only(strict bool), presentation(standard|concise). No mode/model/corpus/tool/
  budget/permission preferences. One active value per owner/kind.
- PreferenceRecord: opaque never-reused ID, trusted owner, positive version, created/updated UTC,
  typed value and canonical record hash. Edit increments version; delete/purge removes active values.
- PreferenceReference: ID and exact version; at most4 selected refs, with unique IDs and target kinds. Foreign/missing IDs are unavailable; stale version conflicts.
- PersonalDraft: native mode/corpus and Fixed paper IDs or Coordinate worker count, selected refs,
  sparse explicit question/filter/style leaves. Omission is preserved in serialization. Null dates
  and false are explicit; empty question is invalid rather than a fallback to a saved topic.
- AppliedField/Preview: exact native request, separate presentation, applied field origins and values,
  explicit overrides and canonical preview hash. Transient only. Submission repeats draft+hash and
  revalidates under the write lock before native admission.
- AppliedContext: trusted owner/task/request hash, selected preference IDs/versions and applied field
  names/hashes; historical companion, with no duplicate preference payload in broad logs.
- RetentionPolicy: owner/task/original-root hash, trusted public-user purpose, version, retained-data
  disclosure and status retained→deletion_pending→deleted. Protection pins are host-owned, scoped
  and purpose-labelled; legacy/missing eligibility is protected. Retry resumes pending deletion,
  never replays research work. Retain original task/request, journal/events/times/hashes and lock inode.
- FeedbackSubmission: immutable opaque ID, trusted owner/time, idempotency key, canonical payload
  hash/bytes, run/workflow/report/manifest/corpus hashes, material-claim occurrence/location, derived
  passage/source/paper/version bindings (1–100, from the selected claim only), unsupported-claim note and unreviewed/unverified status.
- FeedbackReview: immutable event/version/predecessor, trusted local reviewer/time, source basis,
  note and outcome(needs_more_evidence|rejected|accepted_for_development). Not scientific acceptance.
- RegressionDraft: immutable version/predecessor, exact submission/review/source bindings, proposed
  development regression text/expected behavior, development-only unapproved purpose.
- DraftExport: exact draft/review version/hash and export schema/time; no evaluation-file mutation,
  training or model dispatch. Historical original report remains unchanged and protected by its pin.

Personal records are distinct from native task/request/report/provenance/bundle schemas. No personal
record can be registered or cited as corpus evidence. Trusted identity is never accepted in public
payloads. Missing/corrupt/incompatible stores fail passively; reads never migrate or provision.
