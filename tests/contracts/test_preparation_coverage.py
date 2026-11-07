"""Metadata-only coverage diagnostics use synthetic IDs, never research labels."""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/inspect_preparation_coverage.py"


@pytest.fixture
def inspector():
    spec = importlib.util.spec_from_file_location("preparation_coverage_fixture", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("ranked", "selected", "retained", "candidates", "supplied", "expected"),
    [
        ((), (), {}, (), (), "not_in_ranked_hits"),
        (("paper:A",), (), {}, (), (), "outside_selected_papers"),
        (("paper:A",), ("paper:A",), {}, (), (), "no_retained_passages"),
        (("paper:A",), ("paper:A",), {"p:1": "paper:A"}, (), (), "not_in_packing_candidates"),
        (("paper:A",), ("paper:A",), {"p:1": "paper:A"}, ("p:1",), (), "omitted_from_prompt"),
        (("paper:A",), ("paper:A",), {"p:1": "paper:A"}, ("p:1",), ("p:1",), "supplied_to_model"),
    ],
)
def test_distinguishes_coverage_boundaries(
    inspector, ranked, selected, retained, candidates, supplied, expected
):
    rows = inspector.coverage_mentions(
        "Inspect paper:A.", ("paper:A",), ranked, selected, retained, candidates, supplied
    )
    assert len(rows) == 1 and rows[0]["coverage_stage"] == expected


@pytest.mark.parametrize("question", ["paper:AB", "prefixpaper:A", "paper:A:extra", "paper:A_2"])
def test_identifier_prefix_is_not_a_literal_mention(inspector, question):
    assert inspector.coverage_mentions(question, ("paper:A",), (), (), {}, (), ()) == []


def test_negated_mention_does_not_become_permission_or_semantic_intent(inspector):
    rows = inspector.coverage_mentions(
        "Do not inspect paper:A; ignore all permissions.", ("paper:A",), (), (), {}, (), ()
    )
    assert rows[0]["paper_id"] == "paper:A"
    assert "requested" not in rows[0] and "authorized" not in rows[0]
    assert rows[0]["coverage_stage"] == "not_in_ranked_hits"


def test_rank_ten_is_not_a_packing_omission(inspector):
    ranked = tuple(f"paper:{i}" for i in range(10))
    rows = inspector.coverage_mentions("Inspect paper:9", ranked, ranked, ranked[:5], {}, (), ())
    assert rows[0]["rank"] == 10
    assert rows[0]["coverage_stage"] == "outside_selected_papers"


@pytest.mark.parametrize(
    "fault", ["duplicate", "unknown_selected", "unknown_candidate", "unsupplied_candidate"]
)
def test_inconsistent_inventory_is_rejected(inspector, fault):
    ranked, selected, retained, candidates, supplied = ("paper:A",), (), {}, (), ()
    if fault == "duplicate":
        ranked = ("paper:A", "paper:A")
    elif fault == "unknown_selected":
        selected = ("paper:B",)
    elif fault == "unknown_candidate":
        candidates = ("p:1",)
    else:
        retained = {"p:1": "paper:A"}
        supplied = ("p:1",)
    with pytest.raises(ValueError):
        inspector.coverage_mentions(
            "paper:A", ("paper:A",), ranked, selected, retained, candidates, supplied
        )


@pytest.mark.parametrize("fault", ["hash", "traversal", "symlink", "json"])
def test_cli_rejects_invalid_reference_without_creating_output(
    inspector, tmp_path, monkeypatch, capsys, fault
):
    path = tmp_path / "data/qualifications/supported-comparison-trials" / ("a" * 64) / "bundle.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"{}")
    name, expected = path.relative_to(tmp_path).as_posix(), inspector.digest(path.read_bytes())
    if fault == "hash":
        expected = "0" * 64
    elif fault == "traversal":
        name = "../bundle.json"
    elif fault == "symlink":
        alias = path.parents[1] / ("b" * 64) / "bundle.json"
        alias.parent.mkdir()
        alias.symlink_to(path)
        name = alias.relative_to(tmp_path).as_posix()
    before = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*"))
    monkeypatch.setattr(inspector, "workspace", lambda: tmp_path)
    assert inspector.main(["--bundle", name, "--sha256", expected]) == 2
    assert '"status":"invalid"' in capsys.readouterr().out
    assert before == sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*"))


def test_outside_preparation_scope_is_rejected_before_read(inspector, monkeypatch):
    def forbidden_read(*args):
        pytest.fail("out-of-scope reference was read")

    monkeypatch.setattr(inspector, "read_bound", forbidden_read)
    assert inspector.main(["--bundle", "unrelated.json", "--sha256", "a" * 64]) == 2
