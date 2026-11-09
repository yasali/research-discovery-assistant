# Remember/Improve learning record

The agent implemented and tested the controls under the user's whole-guide instruction. No human
prediction, execution, explanation or mastery response is supplied by these generated documents.
The user's delegated Methods-paragraph judgement was recorded as agent review only.

| Understand → predict → execute → inspect → explain exercise | Agent evidence | Human evidence |
| --- | --- | --- |
| Distinguish run state, preferences and feedback | Separate native journal and two personal SQLite stores | Pending |
| Predict explicit false/null versus selected defaults | Sparse preview/admission contract checks | Pending |
| Edit/delete a selected preference while submitting | Independent-process races; stale admission creates no task | Pending |
| Reuse an identical literal after deleting a preference | Explicit literal admitted without stale reference | Pending |
| Explain historical values after preference deletion | Original immutable request retains its admitted values | Pending |
| Retry equal/conflicting feedback keys concurrently | Thread/process idempotency checks preserve first payload | Pending |
| Trace feedback to exact claim/source occurrence | Registered source and report/manifest/hash validation | Pending |
| Review, draft, export, then reject the review basis | Versioned development trail; new export refused after rejection | Pending |
| Predict deletion against execution and protection pins | Execution-lock/journal serialization and pending notice checks | Pending |
| Explain retained data and limits of deletion | Metadata/requests/accounting and external copies remain explicit | Pending |

An applied preference is an explicitly selected current record, not a task summary inferred by a
model. A submitted preview is a proposal: admission must resolve and compare it again. Otherwise a
concurrent edit can silently change the request between inspection and execution. The retained
request is the durable record of what ran; deleting future defaults cannot rewrite it.

Feedback is a separate unverified observation. Review records a local decision about using it for
an unapproved development draft; it does not establish scientific support or authorize training.
The report's claim occurrence and original cited source identities remain fixed. A note can contain
instructions, but those words cannot change permissions, activate models or edit source assets.

Artifact deletion is bounded by durable ownership, eligibility, pins and the same execution lease.
Writing pending first makes an interruption visible. Preserving the root and lock prevents a later
stale writer from publishing a fresh payload over a deletion notice. Retained request values and
independent exports/backups must be explained rather than called erased.

Software checks, the synthetic browser preview, actual model evidence, human learning, source
review, scientific comparison and release are independent. No learning pass follows automatically
from a test, document approval, library import or model-generated explanation.
