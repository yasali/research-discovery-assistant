# Controlled fault drills — 27 October 2026

T022's focused software drill command passed **38 tests**:

```bash
uv run --locked --no-sync pytest tests/contracts/test_evidence.py tests/contracts/test_sources.py::test_frozen_mode_bypasses_missing_text_network tests/unit/test_retrieval.py::test_shared_doi_groups_versions_without_title_merge tests/integration/test_model_transport.py::test_transport_failures_keep_usage_and_exclude_late_output tests/recovery/test_tasks.py -q
```

| Drill | Actual controlled result |
| --- | --- |
| Missing methods/full text | Abstract-only evidence remains partial; a complete full-text methods claim is rejected. Evidence packing preserves whole passages and omissions. |
| Source instructions/control markers | Source control-token strings remain JSON data; thinking is disabled. Model-selected tool calls/thinking channels and unsupplied/other-producer citations are rejected. This is a structural/control-boundary test, not a universal semantic-injection result. |
| Duplicate/version ambiguity | Shared DOI records are grouped without merging unrelated titles; wrong-version and wrong-producing-call citations fail. |
| Unavailable source | Frozen missing-text reads bypass network acquisition. Changed cached source bytes invalidate evidence/results. |
| Cancellation/late output | Cancelled roots cannot publish late findings; observed/unknown usage remains charged. Cancellation is responsive during prompt packing. |
| Crash/recovery | Genuine process exits during dispatch, after response and after checkpoint preserve spend/deadline. Completed/uncertain calls are not resent; compatible saved response checks resume without inference. |
| Incompatible/deadline context | Changed configuration/code/schema, corrupt artifacts, busy/foreign roots and expired deadlines cannot authorize fresh dispatch. |

The full current suite also passes **181 tests, one actual-model test deselected**. It includes source
permission, unsafe XML/private-host, request-size/ownership, budget-race and publication-deadline
boundaries. No protected questions, labels or release gates were altered or inspected.

Actual adapter/model technical evidence remains separately recorded in `pilot-complete.md` and
`model-transport.md`. These controlled drills do not establish source relevance, scientific claim
support, resistance to every semantic attack, learner understanding or Discover acceptance. T013/T023
human review and measured acceptance remain open.
