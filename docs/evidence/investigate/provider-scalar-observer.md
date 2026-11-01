# T038 bounded scalar observer — 1 November 2026

**Offline software verification passed. No new actual-model result or root cause is claimed.**
T037 exposed an opaque error string. The separately pinned diagnostic helper now recognises five
fixed C++ exception categories, strips leading ASCII whitespace inside the original 256-character
framing bound, and inspects at most one JSON-object string wrapper. Exact scalar matches require
the entire string to fit the bound; vector/string range prefixes emit only fixed categories.
These are provider-report labels, not evidence of a particular failed subsystem.

The encoded object uses the same duplicate-key/nonfinite/size guards and fixed enum field shape.
A second encoded string is never decoded. Unknown or private strings, arbitrary keys/values,
error hashes and word order are not retained. New records use v2; old v1 metadata still validates.
Stream delivery, backpressure, headers/status, close, normal adapter accounting and shielding are
unchanged. No CLI, network request, provisioning, application package or dependency was added.

The initial test run recorded 14 expected failures and 39 passes. After implementation, all 53
observer cases pass, including 15 new cases. The full local suite passes **765 tests**, with one
actual-model test deselected. Seven UI checks, Ruff lint/format (218 files) and mypy (51 files,
including the helper) pass. The existing installed-package container passes a synthetic stream,
exact-scalar and encoded-object privacy check with read-only storage, no network and 512 MiB RAM.
These checks establish software behavior, not model quality or learner/source review.

The application package and lock hashes remain unchanged. A fresh 488-file snapshot verifies the
prior pinned artifacts, including T037's immutable helper/driver/results and archived receipts.
No qualification pointer changed during T038. The earlier failed roots and uncertain consumption
remain intact. Zero actual provider requests, qualification refreshes, source requests or comparison
roots occurred. T030 actual acceptance, T031/T020 and scientific/human/release gates remain open.
Any actual use must first declare a separate bounded plan binding this new helper hash.
