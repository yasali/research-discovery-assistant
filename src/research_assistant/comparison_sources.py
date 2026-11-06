"""Pinned public synthetic qualification inputs; never research conclusions or acquisition."""

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Final

from research_assistant.acquisition import _json_object, _reject_constant, read_regular

PUBLIC_FIXTURES_HASH: Final = "0ae9545453ae7e5bcb7b09cf73955b83a91246d664e96e7d9c5d26470b7c575f"


def _inputs() -> tuple[dict[str, Any], Path]:
    filename = "comparison-public-fixtures.json"
    path = Path(__file__).resolve().parents[2] / "configs" / filename
    if not path.is_file():
        path = Path(sys.prefix) / "share" / "research-discovery-assistant" / filename
    raw = read_regular(path, 65_536)
    if hashlib.sha256(raw).hexdigest() != PUBLIC_FIXTURES_HASH:
        raise ValueError("comparison_public_fixture_manifest_changed")
    body = json.loads(raw, object_pairs_hook=_json_object, parse_constant=_reject_constant)
    return body, path.parent


def public_fixture(probe_id: str) -> dict[str, Any]:
    body, _ = _inputs()
    result: dict[str, Any] = body["probes"][probe_id]
    return result


def verify_protocol_files() -> None:
    body, directory = _inputs()
    for name, expected in body["protocol_files"].items():
        if hashlib.sha256(read_regular(directory / name, 65_536)).hexdigest() != expected:
            raise ValueError("comparison_protocol_input_changed")
