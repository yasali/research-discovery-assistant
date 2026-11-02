"""Installed framework with controlled HTTP; no actual conditional model acceptance."""

import json
from types import SimpleNamespace

import pytest
from integration.test_investigate import call, finish
from integration.test_investigate import setup as setup
from test_agent_tokens import agent_files as agent_files
from test_synthesis_finish_policy import policy_files as policy_files
from test_synthesis_finish_policy import selected
from test_tokenizer import counter_files as counter_files

from research_assistant.adapters.model import ModelError
from research_assistant.agent_readiness import qualification_directory
from research_assistant.contracts import RootLimits
from research_assistant.storage import StorageError
from research_assistant.tracing import verify_bundle


@pytest.fixture(
    params=[
        "findings-on-synthesis-v1",
        "findings-on-synthesis-limits-v1",
        "findings-on-synthesis-gaps-v1",
        "findings-on-synthesis-required-gaps-v1",
    ]
)
def runtime_counter(policy_files, request):
    if request.param == "findings-on-synthesis-v1":
        return selected(policy_files)
    from research_assistant.agent_tokens import AgentCounter
    from research_assistant.finish_policies import SynthesisCounterProfile

    profile = SynthesisCounterProfile.from_baseline(
        json.loads(policy_files[2].read_bytes()), policy=request.param
    )
    path = policy_files[3].with_name("runtime-limits-profile.json")
    path.write_text(profile.model_dump_json())
    return AgentCounter(policy_files[0], policy_files[1], path, finish_policy=request.param)


@pytest.mark.asyncio
@pytest.mark.parametrize("forced", [False, True])
async def test_real_sdk_preserves_research_and_projects_only_forced_finish(
    setup, runtime_counter, forced
):
    runner, _, replies, captured, configure, _, _ = setup
    baseline = runner.counter.tools
    runner.counter = runtime_counter
    runner._synthesis_style = "synthesis-2048-v1"
    configure(RootLimits(max_model_calls=1 if forced else 10))
    replies.append([finish()])
    report = await runner.execute("task:tools", "owner:tools")
    assert report.error_code is None and len(captured) == 1
    assert runner.counter.tools == baseline
    assert captured[0]["tools"] == (runner.counter.synthesis_tools if forced else baseline)
    assert captured[0]["options"]["num_predict"] == (2048 if forced else 512)
    bundle = runner.export_bundle("task:tools", "owner:tools")
    assert verify_bundle(bundle) == report
    objects = {o.digest: o.text for o in bundle.objects}
    provenance = json.loads(objects[bundle.task.manifest_hash])
    saved = json.loads(objects[provenance["agent_trace_hash"]])["calls"][0]
    assert saved["sdk_matches"]
    assert saved["synthesis_finish_binding"] == runner.counter.synthesis_binding.model_dump(
        mode="json"
    )
    assert json.loads(saved["wire_json"])["tools"] == captured[0]["tools"]


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["none", "oversized", "unknown", "overrun", "cancelled"])
async def test_two_phase_runtime_keeps_limits_usage_and_candidate_invalidation(
    setup, runtime_counter, monkeypatch, fault
):
    import research_assistant.investigate as module

    runner, service, replies, captured, configure, mutate, _ = setup
    runner.counter = runtime_counter
    runner._synthesis_style = "synthesis-2048-v1"
    configure(RootLimits(max_model_calls=2))
    paper = service.store.get_manifest(service.context.corpus_id).papers[0].paper_id
    final = finish()
    if fault == "oversized":
        final["function"]["arguments"]["gaps"] = ["x" * 241]
    replies.extend([[call("get_paper", {"paper_id": paper})], [final]])
    invalidations = []
    monkeypatch.setattr(module, "_blocked_counter", lambda *args: invalidations.append(args))

    def alter(raw):
        if len(captured) == 2:
            if fault == "unknown":
                raw.pop("eval_count")
            elif fault == "overrun":
                raw["eval_count"] = 2049
            elif fault == "cancelled":
                service.store.transition_task("task:tools", "owner:tools", "cancelled")

    mutate[0] = alter
    if fault in {"overrun", "cancelled"}:
        with pytest.raises(StorageError):
            await runner.execute("task:tools", "owner:tools")
    else:
        report = await runner.execute("task:tools", "owner:tools")
        assert (report.error_code is None) == (fault == "none")
        assert verify_bundle(runner.export_bundle("task:tools", "owner:tools")) == report
    assert len(captured) == 2
    assert [p["options"]["num_predict"] for p in captured] == [512, 2048]
    assert captured[0]["tools"] == runner.counter.tools
    assert captured[1]["tools"] == runner.counter.synthesis_tools
    usage = service.ledger.usage("task:tools", "owner:tools")
    assert usage.model_calls == 2 and usage.tool_attempts == 1
    if fault in {"unknown", "overrun"}:
        assert len(invalidations) == 1 and invalidations[0][2] == qualification_directory(
            runner.settings, runner.counter
        )
    if fault == "unknown":
        assert usage.unresolved == 1 and usage.output_tokens == 2068
    if fault == "overrun":
        assert usage.output_tokens == 2069


@pytest.mark.parametrize("style", ["baseline", "compact-v1", "synthesis-1024-v1"])
def test_unreviewed_policy_style_combinations_fail_before_readiness(setup, runtime_counter, style):
    from research_assistant.investigate import InvestigationRunner

    runner, _, _, captured, _, _, _ = setup
    with pytest.raises(ModelError, match="invalid_agent_policy"):
        InvestigationRunner(
            runner.settings,
            counter=runtime_counter,
            capability_plan=runner.capability_plan,
            policy=runner.policy_path,
            transport=runner.transport,
            synthesis_style=style,
        )
    assert not captured


@pytest.mark.parametrize("fault", ["research", "synthesis", "identity"])
def test_both_actual_native_gates_are_required_before_dispatch(
    setup, runtime_counter, monkeypatch, fault
):
    import research_assistant.investigate as module

    runner, _, _, captured, configure, _, _ = setup
    runner.counter = runtime_counter
    runner._synthesis_style = "synthesis-2048-v1"
    configure()
    counting = module.load_agent_qualification(runner.settings, runner.counter)
    calls = []

    def native(*args, **kwargs):
        final = kwargs.get("synthesis_only", False)
        calls.append(final)
        if (fault == "research" and not final) or (fault == "synthesis" and final):
            raise ModelError("agent_native_capability_not_qualified")
        identity = (
            counting.identity.model_copy(update={"digest": "1" * 64})
            if final and fault == "identity"
            else counting.identity
        )
        return SimpleNamespace(identity=identity, experiment_hash=runner.policy_hash)

    monkeypatch.setattr(module, "load_capability_qualification", native)
    with pytest.raises(ModelError):
        runner.qualify()
    assert calls == ([False] if fault == "research" else [False, True])
    assert not captured


@pytest.mark.asyncio
@pytest.mark.parametrize("forced", [False, True])
async def test_cached_schema_mutation_is_never_projected_as_if_valid(
    setup, runtime_counter, monkeypatch, forced
):
    import research_assistant.investigate as module

    runner, service, _, captured, configure, _, _ = setup
    runner.counter = runtime_counter
    runner._synthesis_style = "synthesis-2048-v1"
    configure(RootLimits(max_model_calls=1 if forced else 10))
    original = module.finish_schema

    def changed(view):
        schema = original(view)
        schema["properties"]["gaps"]["maxItems"] = 4
        return schema

    monkeypatch.setattr(module, "finish_schema", changed)
    report = await runner.execute("task:tools", "owner:tools")
    assert report.error_code == "framework_request_rejected" and not captured
    assert service.ledger.usage("task:tools", "owner:tools").model_calls == 0


@pytest.mark.asyncio
async def test_unforced_finish_retains_original_full_argument_permissions(setup, runtime_counter):
    runner, _, replies, captured, configure, _, _ = setup
    runner.counter = runtime_counter
    runner._synthesis_style = "synthesis-2048-v1"
    configure()
    decision = finish()
    decision["function"]["arguments"]["gaps"] = ["x" * 241]
    replies.append([decision])
    report = await runner.execute("task:tools", "owner:tools")
    assert report.error_code is None and len(captured) == 1
    assert captured[0]["tools"] == runner.counter.tools
    assert verify_bundle(runner.export_bundle("task:tools", "owner:tools")) == report


@pytest.mark.asyncio
@pytest.mark.parametrize("point", ["decision", "tool", "finish"])
async def test_conditional_restart_preserves_both_phases_and_spent_operations(
    setup, runtime_counter, monkeypatch, point
):
    from research_assistant.agent_state import AgentState
    from research_assistant.investigate import InvestigationRunner

    class Crash(BaseException):
        pass

    runner, service, replies, captured, configure, _, _ = setup
    runner.counter = runtime_counter
    runner._synthesis_style = "synthesis-2048-v1"
    before = configure(RootLimits(max_model_calls=2))
    paper = service.store.get_manifest(service.context.corpus_id).papers[0].paper_id
    replies.extend([[call("get_paper", {"paper_id": paper})], [finish()]])
    original = AgentState.save

    def crash(self, task, result, *, terminal=False):
        original(self, task, result, terminal=terminal)
        if (
            (point == "decision" and len(result.calls) == 1 and not result.tools)
            or (point == "tool" and len(result.calls) == 1 and len(result.tools) == 1)
            or (point == "finish" and result.finish is not None)
        ):
            raise Crash()

    monkeypatch.setattr(AgentState, "save", crash)
    with pytest.raises(Crash):
        await runner.execute(before.task_id, before.owner_id)
    monkeypatch.setattr(AgentState, "save", original)
    restarted = InvestigationRunner(
        runner.settings,
        counter=runner.counter,
        capability_plan=runner.capability_plan,
        policy=runner.policy_path,
        transport=runner.transport,
        synthesis_style=runner.synthesis_style,
    )
    report = await restarted.resume(before.task_id, before.owner_id)
    assert report.error_code is None
    assert len(captured) == 2
    assert [p["options"]["num_predict"] for p in captured] == [512, 2048]
    assert captured[0]["tools"] == runner.counter.tools
    assert captured[1]["tools"] == runner.counter.synthesis_tools
    usage = service.ledger.usage(before.task_id, before.owner_id)
    assert (usage.model_calls, usage.tool_attempts, usage.unresolved) == (2, 1, 0)
    after = service.store.get_task(before.task_id, before.owner_id)
    assert (after.created_at, after.deadline_at, after.limits) == (
        before.created_at,
        before.deadline_at,
        before.limits,
    )
    assert verify_bundle(restarted.export_bundle(before.task_id, before.owner_id)) == report


@pytest.mark.asyncio
async def test_conditional_policy_checkpoint_cannot_cross_description_identity(
    setup, policy_files, runtime_counter
):
    from research_assistant.investigate import _Session

    runner, service, _, captured, configure, _, _ = setup
    runner.counter = runtime_counter
    runner._synthesis_style = "synthesis-2048-v1"
    task = configure()
    _Session(runner, task, runner.check(task)).persist()
    if runtime_counter.finish_policy == "findings-on-synthesis-limits-v1":
        runner.counter = selected(policy_files)
    else:
        from research_assistant.agent_tokens import AgentCounter
        from research_assistant.finish_policies import SynthesisCounterProfile

        profile = SynthesisCounterProfile.from_baseline(
            json.loads(policy_files[2].read_bytes()), policy="findings-on-synthesis-limits-v1"
        )
        path = policy_files[3].with_name("other-description-profile.json")
        path.write_text(profile.model_dump_json())
        runner.counter = AgentCounter(
            policy_files[0], policy_files[1], path, finish_policy="findings-on-synthesis-limits-v1"
        )
    with pytest.raises(StorageError, match="checkpoint_incompatible"):
        await runner.resume(task.task_id, task.owner_id)
    assert not captured
    assert service.ledger.usage(task.task_id, task.owner_id).model_calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "completeness,gap_state",
    [
        ("partial", "missing"),
        ("partial", "empty"),
        ("partial", "present"),
        ("insufficient", "missing"),
        ("insufficient", "empty"),
        ("insufficient", "present"),
        ("partial", "unread"),
        ("partial", "wrong_level"),
    ],
)
async def test_forced_finish_requires_explicit_gaps_and_never_repairs_a_response(
    setup, runtime_counter, completeness, gap_state
):
    from research_assistant.corpus import source_reader
    from research_assistant.finish_policies import SYNTHESIS_GAPS_GUIDANCE
    from research_assistant.investigate import FINAL, SYSTEM

    runner, service, replies, captured, configure, _, _ = setup
    runner.counter = runtime_counter
    runner._synthesis_style = "synthesis-2048-v1"
    configure(RootLimits(max_model_calls=2))
    corpus = service.store.get_manifest(service.context.corpus_id)
    passage = next(
        p
        for p in service.store.list_passages(
            corpus.corpus_id, source_reader(service.data_dir, corpus)
        )
        if p.source_type == "full_text"
    )
    arguments = dict(
        completeness=completeness,
        findings=[]
        if completeness == "insufficient"
        else [
            dict(
                claim="Synthetic fixture only",
                level="full_text",
                evidence_ids=[passage.passage_id],
                uncertainty="Fixture uncertainty does not replace explicit gaps",
            )
        ],
    )
    if gap_state != "missing":
        arguments["gaps"] = [] if gap_state == "empty" else ["Synthetic fixture scope"]
    if gap_state == "unread":
        arguments["findings"][0]["evidence_ids"] = ["passage:unread"]
    elif gap_state == "wrong_level":
        arguments["findings"][0]["level"] = "metadata"
    original = json.loads(json.dumps(arguments))
    replies.extend(
        [
            [call("read_passage", dict(passage_id=passage.passage_id))],
            [call("ModelComparison", arguments)],
        ]
    )
    report = await runner.execute("task:tools", "owner:tools")
    expected_error = {
        "missing": "agent_invalid_arguments",
        "empty": "agent_invalid_arguments",
        "unread": "unsupplied_citation",
        "wrong_level": "evidence_level_mismatch",
        "present": None,
    }[gap_state]
    assert report.error_code == expected_error
    if expected_error:
        assert not report.findings
    elif completeness == "partial":
        assert len(report.findings) == 1
    assert len(captured) == 2 and [r["messages"][0]["content"] for r in captured] == [
        SYSTEM,
        SYSTEM + FINAL,
    ]
    assert captured[0]["tools"] == runner.counter.tools
    assert captured[1]["tools"] == runner.counter.synthesis_tools
    assert (SYNTHESIS_GAPS_GUIDANCE in captured[1]["tools"][0]["function"]["description"]) == (
        runner.counter.finish_policy
        in ("findings-on-synthesis-gaps-v1", "findings-on-synthesis-required-gaps-v1")
    )
    usage = service.ledger.usage("task:tools", "owner:tools")
    assert (usage.model_calls, usage.tool_attempts, usage.unresolved) == (2, 1, 0)
    bundle = runner.export_bundle("task:tools", "owner:tools")
    assert verify_bundle(bundle) == report
    objects = {obj.digest: obj.text for obj in bundle.objects}
    provenance = json.loads(objects[bundle.task.manifest_hash])
    trace = json.loads(objects[provenance["agent_trace_hash"]])
    saved = trace["calls"][1]
    assert saved["public_response"]["tool_calls"][0]["function"]["arguments"] == original
    assert saved["synthesis_finish_binding"] == runner.counter.synthesis_binding.model_dump(
        mode="json"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("forced", [False, True])
@pytest.mark.parametrize("gap_state", ["missing", "empty"])
async def test_complete_finish_raw_presence_is_bound_before_sdk_normalization(
    setup, runtime_counter, monkeypatch, forced, gap_state
):
    import langchain_ollama.chat_models as sdk

    from research_assistant.agent_state import SavedCall, history
    from research_assistant.corpus import source_reader

    runner, service, replies, captured, configure, _, _ = setup
    runner.counter = runtime_counter
    runner._synthesis_style = "synthesis-2048-v1"
    task = configure(RootLimits(max_model_calls=2 if forced else 10))
    manifest = service.store.get_manifest(service.context.corpus_id)
    passage = next(
        p
        for p in service.store.list_passages(
            manifest.corpus_id, source_reader(service.data_dir, manifest)
        )
        if p.source_type == "full_text"
    )
    arguments = dict(
        completeness="complete",
        findings=[
            dict(
                claim="Synthetic fixture only", level="full_text", evidence_ids=[passage.passage_id]
            )
        ],
    )
    if gap_state == "empty":
        arguments["gaps"] = []
    original = json.loads(json.dumps(arguments))
    replies.extend(
        [
            [call("read_passage", dict(passage_id=passage.passage_id))],
            [call("ModelComparison", arguments)],
        ]
    )
    normalized = []
    convert = sdk._get_tool_calls_from_response

    def observed(response):
        normalized.append(response)
        return convert(response)

    monkeypatch.setattr(sdk, "_get_tool_calls_from_response", observed)
    proposal = await runner.propose(task.task_id, task.owner_id)
    rejected = (
        forced
        and gap_state == "missing"
        and (runtime_counter.finish_policy == "findings-on-synthesis-required-gaps-v1")
    )
    assert proposal.stop_code == ("agent_invalid_arguments" if rejected else None)
    assert (proposal.finish is None) == rejected
    assert len(captured) == 2 and len(normalized) == (1 if rejected else 2)
    assert (
        proposal.usage.model_calls,
        proposal.usage.tool_attempts,
        proposal.usage.input_tokens,
        proposal.usage.output_tokens,
        proposal.usage.unresolved,
    ) == (2, 1, 200, 40, 0)
    final = proposal.calls[-1]
    assert final["public_response"]["tool_calls"][0]["function"]["arguments"] == original
    assert final["sdk_matches"] is not rejected
    saved = SavedCall.model_validate_json(json.dumps(final))
    expected_view = runtime_counter.synthesis_binding.synthesis_view if forced else "full"
    assert saved.finish_view == expected_view
    messages, pending = history(proposal, task)
    assert messages and not pending
    assert json.loads(final["wire_json"]) == captured[-1]
    if not rejected:
        assert proposal.finish.completeness == "complete" and proposal.finish.gaps == ()
    report = runner._publish(task, proposal)
    assert report.error_code == ("agent_invalid_arguments" if rejected else None)
    assert report.status == ("partial" if rejected else "completed")
    assert len(report.findings) == (0 if rejected else 1)
    assert report.semantic_review == "unreviewed"
    bundle = runner.export_bundle(task.task_id, task.owner_id)

    def denied(*a, **k):
        pytest.fail("portable required-gap bundle verification attempted asset IO")

    monkeypatch.setattr("research_assistant.agent_tokens.read_regular", denied)
    monkeypatch.setattr("research_assistant.adapters.tokenizer.read_regular", denied)
    assert verify_bundle(bundle) == report
    assert len(captured) == 2  # Publication/readers cannot generate a replacement response.
