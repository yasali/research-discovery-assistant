"""Truthful local diagnostics. Later research commands are added with their feature tasks."""

import argparse
import json
import platform
import sqlite3
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

from research_assistant import __version__
from research_assistant.config import ConfigurationError, Settings, load_settings

DEPENDENCIES = (
    "alembic",
    "defusedxml",
    "fastapi",
    "httpx",
    "jinja2",
    "pydantic",
    "sqlalchemy",
    "uvicorn",
)


def presence(path: Path, *, directory: bool = False) -> str:
    """File presence is an observation, never schema or corpus validation."""
    try:
        present = path.is_dir() if directory else path.is_file()
        if present:
            return "present_unverified"
        return "invalid_path_type" if path.exists() else "missing"
    except OSError:
        return "unavailable"


def doctor(settings: Settings) -> dict[str, Any]:
    """Read metadata and path presence only: no socket, process, DB open or mkdir."""
    versions: dict[str, str | None] = {}
    for name in DEPENDENCIES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return {
        "schema_version": 1,
        "version": __version__,
        "status": "not_ready",
        "python": {
            "version": platform.python_version(),
            "supported": sys.version_info[:2] == (3, 12),
        },
        "dependencies": versions,
        "sqlite_version": sqlite3.sqlite_version,
        "storage": {
            "state": presence(settings.data_dir / "state.sqlite3"),
            "schema": "not_checked",
        },
        "corpus": {"state": presence(settings.data_dir / "corpora", directory=True)},
        "model": {
            "state": "not_checked",
            "configured_tag": settings.model_tag,
            "runtime_version": None,
            "compatibility": "not_checked",
        },
        "capabilities": {
            "diagnostics": "available",
            "record_validation": "implemented",
            "storage_services": "implemented",
            "budget_ledger": "implemented",
            "search": "not_implemented",
            "fixed_comparison": "not_implemented",
            "single_agent": "not_implemented",
            "coordinated": "not_implemented",
            "preferences": "not_implemented",
        },
    }


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        prog="research-discovery-assistant",
        description="Local research discovery and passage-backed comparisons.",
        epilog="Implemented: read-only diagnostics. Research workflows are under development.",
    )
    result.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = result.add_subparsers(dest="command", required=True)
    diagnostic = commands.add_parser("doctor", help="Inspect local readiness without provisioning")
    diagnostic.add_argument("--config", type=Path, help="Explicit TOML settings file")
    diagnostic.add_argument(
        "--json", action="store_true", help="Print machine-readable observations"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    arguments = parser().parse_args(argv)
    try:
        settings = load_settings(arguments.config)
    except ConfigurationError:
        print(
            json.dumps(
                {"error": "invalid_configuration", "message": "Cannot load valid settings."}
            ),
            file=sys.stderr,
        )
        return 2
    report = doctor(settings)
    if arguments.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print(f"Research Discovery Assistant {__version__}")
        print(f"Python: {report['python']['version']} (requires 3.12)")
        print(f"Status: {report['status']}")
        print(f"Storage: {report['storage']['state']}; schema not checked")
        print(f"Corpus: {report['corpus']['state']}")
        print(f"Model: not checked ({settings.model_tag})")
        print("Research workflows: not implemented")
    return 0
