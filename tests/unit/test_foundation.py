"""Check the diagnostic boundary: no acquisition, inference or implicit store creation."""

import json
import socket
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from research_assistant import __version__
from research_assistant.cli import main
from research_assistant.config import ConfigurationError, load_settings


def test_doctor_is_read_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)

    def denied(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("doctor attempted a write, database open, network or process call")

    monkeypatch.setattr(socket, "socket", denied)
    monkeypatch.setattr(sqlite3, "connect", denied)
    monkeypatch.setattr(subprocess, "Popen", denied)
    monkeypatch.setattr(Path, "mkdir", denied)

    assert main(["doctor", "--json"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["status"] == "not_ready"
    assert output["version"] == __version__
    assert output["python"]["supported"] is True
    assert output["storage"]["state"] == "missing"
    assert output["corpus"]["state"] == "missing"
    assert output["model"]["state"] == "not_checked"
    assert output["capabilities"]["fixed_comparison"] == "not_implemented"
    assert list(tmp_path.iterdir()) == []


def test_present_files_do_not_become_a_verified_corpus_or_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    data = tmp_path / "data"
    (data / "corpora").mkdir(parents=True)
    store = data / "state.sqlite3"
    store.write_bytes(b"not a database")
    assert main(["doctor", "--json"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["storage"]["state"] == "present_unverified"
    assert output["corpus"]["state"] == "present_unverified"
    assert output["status"] == "not_ready"
    assert store.read_bytes() == b"not a database"


def test_config_paths_are_relative_to_config_file(tmp_path: Path) -> None:
    config_dir = tmp_path / "settings"
    config_dir.mkdir()
    path = config_dir / "local.toml"
    path.write_text('data_dir = "../research-data"\n')
    settings = load_settings(path)
    assert settings.data_dir == tmp_path / "research-data"
    assert not settings.data_dir.exists()


@pytest.mark.parametrize(
    "content",
    [
        'unexpected = "value"',
        "model_tag = true",
        'model_tag = "  "',
        'model_endpoint = "https://example.org"',
        'model_endpoint = "http://localhost:11434"',
        'model_endpoint = "http://127.0.0.1:11434/api/chat"',
        'model_endpoint = "http://127.0.0.1:11434?secret=private"',
        'model_endpoint = "http://127.0.0.1:99999"',
        'model_endpoint = "http://127.0.0.1:0"',
        'data_dir = ""',
        "data_dir = true",
        'expected_model_digest = "unknown"',
        "invalid toml = [",
    ],
)
def test_invalid_config_is_rejected(tmp_path: Path, content: str) -> None:
    path = tmp_path / "local.toml"
    path.write_text(content)
    with pytest.raises(ConfigurationError, match="invalid_configuration"):
        load_settings(path)


def test_config_error_does_not_echo_secrets(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "local.toml"
    path.write_text('model_endpoint = "http://user:secret-canary@127.0.0.1:11434"')
    assert main(["doctor", "--config", str(path), "--json"]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "secret-canary" not in output.err
    assert json.loads(output.err)["error"] == "invalid_configuration"


def test_missing_and_oversized_config_are_safe_errors(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="invalid_configuration"):
        load_settings(tmp_path / "missing.toml")
    path = tmp_path / "large.toml"
    path.write_bytes(b"#" * 65_537)
    with pytest.raises(ConfigurationError, match="invalid_configuration"):
        load_settings(path)


def test_module_import_and_help_from_a_clean_working_directory(tmp_path: Path) -> None:
    # Verify the installed package rather than relying on pytest's source-path setting.
    for arguments in [
        ["-c", "import research_assistant; print(research_assistant.__version__)"],
        ["-m", "research_assistant", "--help"],
        ["-m", "research_assistant", "--version"],
    ]:
        result = subprocess.run(
            [sys.executable, *arguments],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []
