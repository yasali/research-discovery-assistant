"""Explicit installed-wheel smoke, run from an empty directory; no provider traffic."""

import argparse
import asyncio
import contextlib
import io
import json
import sys
from pathlib import Path

import httpx
from sqlalchemy import text

import research_assistant
from research_assistant.api import create_app
from research_assistant.cli import main
from research_assistant.code_identity import default_model_profile, lock_hash
from research_assistant.config import Settings
from research_assistant.storage import SCHEMA_REVISION, Store, migrate


async def verify(expected_lock: str) -> None:
    assert Path(research_assistant.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    assert lock_hash() == expected_lock
    assert default_model_profile().is_file()
    assert not Path("data").exists()
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        assert main(["doctor", "--json"]) == 0
    diagnosis = json.loads(output.getvalue())
    assert diagnosis["storage"]["state"] == "missing"
    assert diagnosis["model"]["state"] == "not_checked"
    assert not Path("data").exists()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(Settings())),
        base_url="http://127.0.0.1:8002",
    ) as client:
        assert (await client.get("/")).status_code == 200
        assert (await client.get("/static/app.js")).status_code == 200
        assert (await client.get("/api/corpora")).json() == {"corpora": []}
    assert not Path("data").exists()
    journal = Path("explicit-journal/state.sqlite3")
    migrate(journal)
    with Store(journal).transaction() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == (
            SCHEMA_REVISION
        )
    print(
        json.dumps(
            {
                "installed_wheel": "passed",
                "lock_hash": lock_hash(),
                "packaged_profile": "present",
                "empty_ui": "passed",
                "explicit_migrations": "passed",
                "provider_calls": 0,
                "semantic_review": "not_performed",
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-lock", required=True)
    asyncio.run(verify(parser.parse_args().expected_lock))
