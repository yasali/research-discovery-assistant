# Coordinate T002 durable worker state

Implemented isolated immutable worker snapshots/evidence and one serialized expected-pointer CAS
parent manifest over existing Store transactions. Root owner/request/config/source/lock/code and
original deadline stay bound. Completed worker objects are reusable; unmatched, uncertain, orphan,
conflicting or cross-worker objects cannot become a replay/grant. Original tables and legacy field
schemas are unchanged; only the explicit supported(single,coordinate-v1) property pair was added.

All 77 affected cases, including 17 state cases, plus Ruff/format/mypy pass. Tests cover threaded
sibling updates, checkpoint conflict, preserved spent/unknown charges, exact original clocks and
source changes, completed reuse without dispatch, cancellation, rehashed slot swaps and expiry
while immutable objects are being written. Expiry rolls back the root pointer; orphan files remain
unadopted. The writer stays locked through SQL commit and expected-pointer update.

Imports/construction do not provision storage. No model or source request, child root/budget,
opaque graph checkpoint, migration, actual qualification or main-preview change occurred.
[Checks and hashes](state.json).
