"""Controlled tiny tokenizer assets test identity/loading boundaries, not real token parity."""

import hashlib
import json
from importlib.metadata import version
from pathlib import Path

import pytest
from tokenizers import Tokenizer
from tokenizers.models import WordLevel

from research_assistant.adapters.model import ModelError
from research_assistant.adapters.tokenizer import QwenCounter


@pytest.fixture
def counter_files(tmp_path: Path) -> tuple[Path, Path]:
    data = tmp_path / "data"
    asset_dir = data / "models" / "fixture"
    asset_dir.mkdir(parents=True)
    template = (
        "{% for m in messages %}{{ '<|im_start|>' + m['role'] + '\n' + m['content'] "
        "+ '<|im_end|>\n' }}{% endfor %}{{ '<|im_start|>assistant\n' }}"
    )
    contents = {
        "tokenizer.json": Tokenizer(WordLevel({"[UNK]": 0}, unk_token="[UNK]")).to_str().encode(),
        "tokenizer_config.json": json.dumps(
            {"chat_template": template, "add_bos_token": False}
        ).encode(),
        "config.json": b"{}",
        "LICENSE": b"Synthetic fixture only",
    }
    assets = {}
    for name, raw in contents.items():
        (asset_dir / name).write_bytes(raw)
        assets[name] = {
            "path": f"data/models/fixture/{name}",
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
    profile = {
        "profile_version": "qwen-local-v1",
        "runtime_version": "0.40.11",
        "ollama_template_sha256": "0" * 64,
        "model_tag": "fixture-model",
        "expected_digest": "0" * 64,
        "tokenizer": {
            "implementation": "tokenizers",
            "implementation_version": version("tokenizers"),
            "assets": assets,
            "vocabulary_size": 1,
            "chat_template_sha256": hashlib.sha256(template.encode()).hexdigest(),
        },
    }
    path = tmp_path / "profile.json"
    path.write_text(json.dumps(profile))
    return data, path


def test_assets_load_read_only_then_changed_bytes_fail(counter_files) -> None:
    data, profile = counter_files
    originals = {path: path.read_bytes() for path in (data / "models" / "fixture").iterdir()}
    counter = QwenCounter(data, profile)
    counter.validate_assets()
    assert counter.exact is False
    assert originals == {path: path.read_bytes() for path in originals}
    asset = data / "models" / "fixture" / "tokenizer.json"
    asset.write_bytes(b"changed")
    with pytest.raises(ModelError, match="tokenizer_unavailable_or_changed"):
        counter.validate_assets()


def test_assets_cannot_escape_data_and_unexpected_implementation_fails(counter_files) -> None:
    data, path = counter_files
    profile = json.loads(path.read_bytes())
    profile["tokenizer"]["assets"]["tokenizer.json"]["path"] = "data/models/../outside.json"
    path.write_text(json.dumps(profile))
    with pytest.raises(ModelError, match="tokenizer_unavailable_or_changed"):
        QwenCounter(data, path)
    profile["tokenizer"]["implementation_version"] = "unqualified"
    path.write_text(json.dumps(profile))
    with pytest.raises(ModelError, match="tokenizer_unavailable_or_changed"):
        QwenCounter(data, path)
