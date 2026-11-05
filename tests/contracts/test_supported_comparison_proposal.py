"""Prospective design tooling only; fixtures cannot qualify or execute a comparison."""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/supported_comparison_proposal.py"


def module():
    spec = importlib.util.spec_from_file_location("proposal_tool", SCRIPT)
    assert spec and spec.loader
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def test_import_and_describe_are_passive(monkeypatch, tmp_path):
    def denied(*args, **kwargs):
        pytest.fail("proposal performed execution or provisioning")

    monkeypatch.setattr(Path, "mkdir", denied)
    monkeypatch.setattr("sqlite3.connect", denied)
    monkeypatch.setattr("socket.socket.connect", denied)
    monkeypatch.setattr("subprocess.Popen", denied)
    m = module()
    proposal = m.build_proposal(ROOT)
    assert proposal["execution_authorized"] is False
    assert proposal["execution_manifest"] is None
    assert proposal["human_records"] is None
    assert proposal["qualification_manifest"] is None
    assert proposal["allocation"] == {"action_selection": 512, "report_synthesis": 2048}
    assert len(proposal["planned_slots"]) == 15
    assert all(row["status"] == "not_started" for row in proposal["planned_slots"])
    assert not (tmp_path / "absent").exists()


@pytest.mark.parametrize(
    "field,value",
    [
        ("execution_authorized", True),
        ("execution_authorized", 0),
        ("purpose", "execute"),
        ("execution_manifest", {}),
        ("human_records", {"approved": True}),
        ("qualification_manifest", {"copied": True}),
        ("unknown", "override"),
    ],
)
def test_no_approval_execution_or_extra_field_can_be_added(field, value):
    m = module()
    body = m.build_proposal(ROOT)
    body[field] = value
    with pytest.raises(m.ProposalError):
        m.validate_proposal(m.encode(body), ROOT)


@pytest.mark.parametrize("mutation", ["allocation", "limits", "question", "delta", "slot"])
def test_bound_protocol_and_schedule_cannot_be_relabelled(mutation):
    m = module()
    body = m.build_proposal(ROOT)
    if mutation == "allocation":
        body["allocation"]["report_synthesis"] = 4000
    elif mutation == "limits":
        body["root_limits"]["deadline_seconds"] = 240
    elif mutation == "question":
        body["tasks"][0]["question"] = "Changed"
    elif mutation == "delta":
        body["description_delta"]["replacement"] += " Extra instruction."
    else:
        body["planned_slots"][0]["status"] = "passed"
    with pytest.raises(m.ProposalError):
        m.validate_proposal(m.encode(body), ROOT)


@pytest.mark.parametrize("raw", [b"{}", b"[]", b"null", b'{"x":1,"x":2}', b'{"x":NaN}'])
def test_malformed_or_duplicate_input_rejected(raw):
    m = module()
    with pytest.raises(m.ProposalError):
        m.validate_proposal(raw, ROOT)


def test_canonical_encoding_and_reference_drift_are_distinct():
    m = module()
    body = m.build_proposal(ROOT)
    raw = m.encode(body)
    assert m.validate_proposal(raw, ROOT) == body
    with pytest.raises(m.ProposalError):
        m.validate_proposal(json.dumps(body).encode(), ROOT)
    old = copy.deepcopy(body)
    old["reference_application_hash"] = "0" * 64
    assert m.validate_proposal(m.encode(old), ROOT) == old
    assert m.assess(old)["application_reference_current"] is False
    assert m.assess(old)["execution_supported"] is False


def test_changed_parent_rejected_before_following_any_reference(tmp_path, monkeypatch):
    m = module()
    path = tmp_path / "configs/investigate-development.json"
    path.parent.mkdir()
    path.write_text('{"frozen_file_sha256":{"outside":"ignored"}}')
    reads = []
    original = m.read_regular

    def read(path, maximum):
        reads.append(path)
        return original(path, maximum)

    monkeypatch.setattr(m, "read_regular", read)
    with pytest.raises(m.ProposalError):
        m.build_proposal(tmp_path)
    assert reads == [path]


def test_prepare_is_exclusive_and_check_reads_exact_pinned_bytes(tmp_path):
    m = module()
    target = tmp_path / "experiments/supported-comparison-proposals/example"
    body = m.build_proposal(ROOT)
    m.prepare(target, body, tmp_path)
    raw = (target / "proposal.json").read_bytes()
    before = raw
    with pytest.raises(m.ProposalError):
        m.prepare(target, body, tmp_path)
    assert (target / "proposal.json").read_bytes() == before
    assert m.read_proposal(target / "proposal.json", m.digest(raw), tmp_path, ROOT) == body
    with pytest.raises(m.ProposalError):
        m.read_proposal(target / "proposal.json", "0" * 64, tmp_path, ROOT)


@pytest.mark.parametrize("suffix", ["../escape", "bad/nested", "UPPER", ".hidden", "x.json"])
def test_output_path_is_one_explicit_planning_directory(tmp_path, suffix):
    m = module()
    with pytest.raises(m.ProposalError):
        m.prepare(tmp_path / "experiments/supported-comparison-proposals" / suffix, {}, tmp_path)


def test_symlinked_output_and_input_are_rejected(tmp_path):
    m = module()
    base = tmp_path / "experiments/supported-comparison-proposals"
    base.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (base / "linked").symlink_to(outside, target_is_directory=True)
    with pytest.raises(m.ProposalError):
        m.prepare(base / "linked", m.build_proposal(ROOT), tmp_path)
    real = base / "real"
    m.prepare(real, m.build_proposal(ROOT), tmp_path)
    (real / "link.json").symlink_to(real / "proposal.json")
    with pytest.raises(m.ProposalError):
        m.read_proposal(real / "link.json", "0" * 64, tmp_path, ROOT)


def test_invalid_proposal_cannot_claim_a_directory_or_a_valid_assessment(tmp_path):
    m = module()
    target = tmp_path / "experiments/supported-comparison-proposals/invalid"
    body = m.build_proposal(ROOT)
    body["execution_authorized"] = True
    with pytest.raises(m.ProposalError):
        m.prepare(target, body, tmp_path)
    with pytest.raises(m.ProposalError):
        m.assess(body)
    assert not target.exists()


def test_oversize_and_bad_hashes_are_bounded():
    m = module()
    with pytest.raises(m.ProposalError):
        m.validate_proposal(b" " * (m.MAXIMUM + 1))
    body = m.build_proposal(ROOT)
    body["reference_application_hash"] = "not-a-hash"
    with pytest.raises(m.ProposalError):
        m.validate_proposal(m.encode(body))


def test_original_executor_rejects_new_design_and_no_run_command_exists(capsys):
    from pydantic import ValidationError

    from research_assistant.investigate_comparison import ExecutionManifest

    m = module()
    with pytest.raises(ValidationError):
        ExecutionManifest.model_validate_json(m.encode(m.build_proposal(ROOT)))
    with pytest.raises(SystemExit) as error:
        m.main(["run"])
    assert error.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


def test_proposal_does_not_open_the_existing_runtime_factories(tmp_path, monkeypatch):
    from research_assistant.adapters.model import ModelError
    from research_assistant.agent_tokens import AgentCounter
    from research_assistant.agent_variants import BoundDescriptionVariant
    from research_assistant.config import Settings
    from research_assistant.investigate_comparison import PARENT_HASH
    from research_assistant.workflow import FixedWorkflow

    variant = BoundDescriptionVariant.load(
        ROOT / "configs/investigate-development.json", PARENT_HASH
    )

    def denied(*args, **kwargs):
        pytest.fail("unsupported runtime reached assets or storage")

    monkeypatch.setattr("research_assistant.agent_tokens.read_regular", denied)
    monkeypatch.setattr("research_assistant.storage.Store.__init__", denied)
    with pytest.raises(ValueError, match="invalid_comparison_output_limit"):
        FixedWorkflow(Settings(data_dir=tmp_path / "absent"), comparison_output_limit=2048)
    with pytest.raises(ModelError, match="agent_counter_unavailable_or_changed"):
        AgentCounter(
            tmp_path / "absent",
            tmp_path / "absent-base.json",
            tmp_path / "absent-profile.json",
            finish_policy="findings-on-synthesis-required-gaps-v1",
            description_variant=variant,
        )
    assert not (tmp_path / "absent").exists()
