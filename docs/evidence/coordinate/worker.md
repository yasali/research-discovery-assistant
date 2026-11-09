# Coordinate T003 actual worker adapter

The installed LangChain create_agent/SDK loop runs delegated requests over the original real task
and ledger. Worker-local histories, usage, cancellation and snapshots share root-global token
planning and atomic reservations. A model-turn lock spans admission, RPC, reconciliation and
snapshot persistence. Ordinary512 and forced2048 wires remain unchanged. No child task/budget,
new deadline, parent synthesis call or hidden retry was introduced.

All148 affected tests pass, including11 worker cases, existing Single execution/recovery/evidence,
legacy schemas and Coordinate state. Ruff, formatting and mypy pass. Controlled cases demonstrate
two isolated loops, source-tool namespaces, sibling usage, local action caps, original forced
synthesis, known-history resume without repeating a tool, uncertain-charge refusal, terminal and
cross-worker replay denial, cancellation and fixture/provider separation.

An added cancellation test initially exposed a pre-run budget check returning task_inactive.
The worker now checks parent cancellation before entering the inherited loop; the full148-test
batch passed after that fix. Development failures remain in the hashed logs.

These are software/controlled-HTTP results, not actual model qualification or scientific review.
The separate main checkout/app and its active Single proof remain unchanged. T004 aggregation
and the parent graph remain pending. [Check inventory](worker.json).
