# Coordinate implementation research

Local installed primary code inspected on 2026-11-09. Research agents were used as explicitly
required by the Spec Kit planning skill; no protected evaluation/model/network IO occurred.

1. **Actual graph API**: LangGraph1.2.18/checkpoint4.3.1, LangChain1.4.7/core1.7.0 are already
   installed/locked. StateGraph(context_schema=Host), Send, Annotated immutable-map reducer and
   RetryPolicy(max_attempts=1) work with compile(checkpointer=False,cache=None,store=None).
   A temporary three-job/two-concurrency prototype verified one join, failure packets and saved
   packet reuse with zero repeated workers. No package upgrade is needed.
2. **Root compatibility**: Preserve ResearchRequest, ResearchInput, TaskRecord and legacy provenance
   field schemas. A CoordinateSubmission/Plan companion carries public mode. The actual parent
   stores the unchanged Single-shaped request and a supported coordinate-v1 workflow pair. Dedicated
   routes and artifact schema dispatch prevent accidental legacy execution/interpretation.
3. **Worker seam**: Calling InvestigationRunner.execute per worker is invalid: it reacquires the
   root lease, owns the single checkpoint pointer and publishes the root. Reuse _Session.run's real
   create_agent loop through an explicit trusted execution context. Original TaskRecord remains
   unchanged; delegated request/history, namespaced operations, worker checkpoint sink and local
   cancellation are separate. Do not fabricate child roots or mutate root requests.
4. **Admission**: Existing BudgetLedger.reserve is already globally atomic. T113's first conservative
   native input estimate was7875 and forced finish4587; small equal token shares cannot run it.
   Use the original shared20k/4k pool, per-worker action caps and one model-turn gate through
   reconciliation. Plan forced synthesis against global remaining capacity and worker action
   remainder; observation/checkpoint usage is worker-local. Pending sibling work is not unknown
   consumption; true uncertain usage blocks new work. No coordinator model call or fake hold.
5. **Host synthesis**: Preserve validated worker claims/qualifiers/citations verbatim, exact-object
   dedup only, explicit omitted/failed-role gaps. Dedup a citation by source identity excluding
   producer_id, retain the first existing citation in stable role order and record every producing
   origin separately. A new model synthesis would cost input/output and require another policy;
   deterministic aggregation satisfies the guide and avoids unsupported cross-worker conclusions.
6. **Durability**: AgentState cannot serve concurrent workers; it owns the parent pointer and
   checks whole-root reservation history. Persist private immutable worker snapshots referenced by
   one strict parent manifest. A serialized writer commits expected-pointer CAS inside the existing
   Store transaction. Orphan objects are never auto-adopted. Scope reservation inventory per worker
   for history, globally for root totals; resume never resets deadline or repeats uncertain IO.
7. **Cancellation**: Installed LangGraph surfaces worker CancelledError as NodeCancelledError.
   Handle both for true parent cancellation. Worker timeout must not call the legacy _Session.cancel
   root transition. Finally-counter invalidation must use the worker's own unresolved reservations,
   preventing a successful worker from invalidating readiness while a sibling is in flight.
8. **Exposure**: Dedicated Coordinate CLI/API routes plus owner-checked report/trace/export allow
   preserving old modes/schema outputs. Existing frontend Fixed-only assumptions must become
   explicit checks. Single/Coordinate activation depends on current qualified code after merge.
