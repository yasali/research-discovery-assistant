"""Truthful local diagnostics. Later research commands are added with their feature tasks."""

import argparse
import asyncio
import json
import os
import platform
import sqlite3
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

from research_assistant import __version__
from research_assistant.code_identity import (
    default_agent_check_plan,
    default_agent_policy,
    default_agent_profile,
    default_capability_plan,
    default_model_profile,
)
from research_assistant.config import ConfigurationError, Settings, load_settings

DEPENDENCIES = (
    "alembic",
    "defusedxml",
    "fastapi",
    "httpx",
    "jinja2",
    "langchain",
    "langchain-core",
    "langchain-ollama",
    "langgraph",
    "ollama",
    "pydantic",
    "tokenizers",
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
            "metadata_collection": "implemented",
            "bioc_parser": "implemented",
            "evidence_packing": "implemented",
            "citation_validation": "implemented",
            "search": "implemented",
            "fixed_comparison": "implemented",
            "langchain_integration": "bounded_agent_implemented",
            "single_agent": "implemented_public_execution_blocked",
            "coordinated": "langgraph_parent_implemented_public_execution_blocked",
            "preferences": "implemented_explicit_controls",
            "personal_feedback": "implemented_unverified_development_only",
            "report_retention": "implemented_guarded_owned_artifacts",
        },
    }


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        prog="research-discovery-assistant",
        description="Local research discovery and passage-backed comparisons.",
        epilog="Frozen search and fixed comparisons are available in the local interface.",
    )
    result.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = result.add_subparsers(dest="command", required=True)
    from research_assistant.personal_cli import register

    register(commands)
    diagnostic = commands.add_parser("doctor", help="Inspect local readiness without provisioning")
    diagnostic.add_argument("--config", type=Path, help="Explicit TOML settings file")
    diagnostic.add_argument(
        "--json", action="store_true", help="Print machine-readable observations"
    )
    collect = commands.add_parser("collect", help="Collect/cache bounded OpenAlex metadata")
    collect.add_argument("--config", required=True, type=Path, help="Topic JSON configuration")
    collect.add_argument("--settings", type=Path, help="Optional application TOML settings")
    collect.add_argument(
        "--limit", type=int, default=50, help="Maximum candidate records to inspect"
    )
    collect.add_argument("--json", action="store_true", help="Print JSON (also the default)")
    collect.add_argument(
        "--retry-uncertain",
        action="store_true",
        help="Explicitly retry one crash-uncertain attempt",
    )
    freeze = commands.add_parser("freeze", help="Publish a cached development collection")
    freeze.add_argument("--collection", required=True)
    index = commands.add_parser("build-index", help="Build a frozen lexical index")
    index.add_argument("--corpus", required=True)
    search = commands.add_parser("search", help="Search a frozen corpus without a model")
    search.add_argument("--corpus", required=True)
    search.add_argument("--query", required=True)
    search.add_argument("--limit", type=int, default=10)
    modes = commands.add_parser(
        "modes", help="Read configured fixed/single mode availability without model work"
    )
    modes.add_argument("--json", action="store_true", help="Print JSON availability")
    coordinate = commands.add_parser("coordinate", help="Coordinate controls and saved artifacts")
    coordinated = coordinate.add_subparsers(dest="coordinate_action", required=True)
    for name in ("availability", "create", "status", "trace", "cancel", "resume", "export"):
        command = coordinated.add_parser(name)
        command.add_argument("--settings", type=Path, help="Optional application TOML settings")
        if name == "create":
            command.add_argument("--question", required=True)
            command.add_argument("--corpus", required=True)
            command.add_argument("--workers", type=int, choices=(1, 2, 3), default=2)
        elif name != "availability":
            command.add_argument("--task", required=True)
        if name == "export":
            command.add_argument("--format", choices=("markdown", "bundle"), default="markdown")
            command.add_argument("--output", type=Path)
    mcp_command = commands.add_parser(
        "mcp", help="Host-bound read-only frozen stdio protocol session"
    )
    mcp_command.add_argument("--corpus", required=True)
    mcp_command.add_argument("--settings", type=Path)
    serve = commands.add_parser("serve", help="Serve the local search and evidence interface")
    serve.add_argument("--port", type=int, default=8002)
    text_import = commands.add_parser("import-text", help="Import explicitly permitted BioC text")
    text_import.add_argument("--manifest", required=True, type=Path)
    text_import.add_argument(
        "--live", action="store_true", help="Allow registered BioC acquisition"
    )
    text_import.add_argument("--reparse-cached", help="Reparse a failed single-text cached SHA-256")
    text_import.add_argument(
        "--retry-failed", action="store_true", help="Explicitly retry one transient import failure"
    )
    rights = commands.add_parser(
        "inspect-rights", help="Inspect registered PMC front-matter rights"
    )
    rights.add_argument("--collection", required=True)
    rights.add_argument("--paper", required=True)
    rights.add_argument("--pmc", required=True)
    rights.add_argument("--live", action="store_true")
    curate = commands.add_parser("curate-pilot", help="Select at most fifty cached pilot records")
    curate.add_argument("--manifest", required=True, type=Path)
    model_check = commands.add_parser(
        "model-check", help="Read local model identity without inference"
    )
    model_smoke = commands.add_parser(
        "model-smoke", help="Run two bounded public local-model probes"
    )
    model_smoke.add_argument(
        "--qualify", action="store_true", help="Save protocol qualification if both probes pass"
    )
    for command in (model_check, model_smoke):
        command.add_argument("--profile", type=Path, default=default_model_profile())
    integration = commands.add_parser(
        "integration-smoke", help="Explicit bounded public direct/LangChain protocol comparison"
    )
    integration.add_argument("--backend", choices=("langchain",), required=True)
    integration.add_argument("--profile", type=Path, default=default_model_profile())
    counter_smoke = commands.add_parser(
        "agent-counter-smoke",
        help="Explicitly run five public full-history counting probes",
        description=(
            "Run five public counting probes on the existing local model, with no tool execution."
        ),
    )
    counter_smoke.add_argument("--profile", type=Path, default=default_agent_profile())
    counter_smoke.add_argument("--base-profile", type=Path, default=default_model_profile())
    counter_smoke.add_argument(
        "--qualify",
        action="store_true",
        help="Save a separate counter qualification or failed receipt",
    )
    capability = commands.add_parser(
        "agent-capability-probes",
        help="Run ten public native-tool capability tasks",
        description=(
            "Explicitly run ten independent bounded public native-tool tasks "
            "on the existing local model."
        ),
    )
    capability.add_argument("--profile", type=Path, default=default_agent_profile())
    capability.add_argument("--base-profile", type=Path, default=default_model_profile())
    capability.add_argument("--plan", type=Path, default=default_capability_plan())
    capability.add_argument(
        "--experiment", type=Path, help="Explicit approved one-instruction experiment JSON"
    )
    capability.add_argument(
        "--qualify",
        action="store_true",
        help="Save actual capability readiness or a failed receipt",
    )
    agent_smoke = commands.add_parser(
        "agent-smoke", help="Explicitly run one bounded frozen-corpus agent check"
    )
    agent_smoke.add_argument("--plan", type=Path, default=default_agent_check_plan())
    agent_smoke.add_argument("--profile", type=Path, default=default_agent_profile())
    agent_smoke.add_argument("--base-profile", type=Path, default=default_model_profile())
    agent_smoke.add_argument("--capability-plan", type=Path, default=default_capability_plan())
    agent_smoke.add_argument("--policy", type=Path, default=default_agent_policy())
    run = commands.add_parser("run", help="Run one recorded comparison in an available mode")
    request_source = run.add_mutually_exclusive_group(required=True)
    request_source.add_argument("--query", help="New exact research question")
    request_source.add_argument("--task", help="Execute an existing owned queued original root")
    run.add_argument("--corpus")
    run.add_argument("--workers", type=int, choices=(1, 2, 3), help="New Coordinate request only")
    run.add_argument(
        "--paper",
        action="append",
        default=[],
        help="Explicit registered paper ID (Fixed only; up to five)",
    )
    run.add_argument(
        "--mode",
        choices=("fixed", "single", "coordinate", "coordinated"),
        default="fixed",
        help="Agent modes require their current readiness proofs; coordinated is a CLI alias",
    )
    run.add_argument("--full-text-only", action="store_true")
    run.add_argument("--year-from", type=int)
    run.add_argument("--year-to", type=int)
    task_commands = []
    for name, description in (
        ("status", "Read recorded task status without starting work"),
        ("trace", "Read saved provenance or non-report task diagnostics"),
        ("cancel", "Cancel an owned task without resetting usage"),
        ("resume", "Explicitly recover a compatible interrupted task"),
        ("export", "Print a verified saved report or portable bundle"),
        ("claims", "Export report-bound material claim IDs for independent review"),
        ("score", "Score explicitly supplied claim audits without inference"),
        ("reviews", "Verify and read separate saved review records without inference"),
    ):
        command = commands.add_parser(name, help=description)
        command.add_argument("--run", required=True)
        task_commands.append(command)
        if name == "export":
            command.add_argument("--format", choices=("markdown", "bundle"), default="markdown")
        if name == "score":
            command.add_argument("--audits", type=Path, required=True)
            command.add_argument("--review", type=Path)
    inspect_bundle = commands.add_parser("inspect-bundle", help="Verify a portable run offline")
    inspect_bundle.add_argument("--path", type=Path, required=True)
    evaluate = commands.add_parser("eval", help="Record development runs after label review")
    evaluate.add_argument("--split", choices=("dev",), default="dev")
    evaluate.add_argument(
        "--config", type=Path, required=True, help="Explicit evaluation JSON plan"
    )
    compare = commands.add_parser("compare", help="Compare registered runs under recorded controls")
    compare.add_argument("--runs", nargs="+", required=True)
    comparison_commands = []
    for name in ("comparison-check", "comparison-run"):
        command = commands.add_parser(
            name,
            help="Check the frozen comparison passively"
            if name.endswith("check")
            else "Explicitly execute the qualified frozen comparison once",
        )
        command.add_argument("--plan", type=Path, required=True)
        command.add_argument("--manifest", type=Path, required=name.endswith("run"))
        comparison_commands.append(command)
    for command in (
        freeze,
        index,
        search,
        modes,
        serve,
        text_import,
        rights,
        curate,
        model_check,
        model_smoke,
        run,
        evaluate,
        compare,
        *task_commands,
        integration,
        counter_smoke,
        agent_smoke,
        capability,
        *comparison_commands,
    ):
        command.add_argument("--settings", type=Path, help="Optional application TOML settings")
    return result


def main(argv: list[str] | None = None) -> int:
    command_parser = parser()
    arguments = command_parser.parse_args(argv)
    if arguments.command == "run":
        if arguments.task and (
            arguments.corpus is not None
            or arguments.paper
            or arguments.year_from is not None
            or arguments.year_to is not None
            or arguments.full_text_only
            or arguments.workers is not None
        ):
            command_parser.error(
                "--task preserves its original request; no new request fields are allowed"
            )
        if arguments.query is not None and arguments.corpus is None:
            command_parser.error("--query requires --corpus")
        if arguments.workers is not None and arguments.mode not in {"coordinate", "coordinated"}:
            command_parser.error("--workers requires Coordinate mode")
        if arguments.paper and arguments.mode in {"coordinate", "coordinated"}:
            command_parser.error("Explicit papers require Fixed mode")
    if arguments.command == "mcp":
        from research_assistant.mcp_cli import execute

        return execute(arguments)
    if arguments.command == "personal":
        from research_assistant.personal_cli import execute

        return execute(arguments)
    if arguments.command == "collect":
        return _collect_command(arguments)
    if arguments.command == "inspect-bundle":
        return _inspect_bundle(arguments.path)
    if arguments.command == "coordinate":
        return _coordinate_command(arguments)
    if arguments.command in {
        "freeze",
        "build-index",
        "search",
        "modes",
        "serve",
        "import-text",
        "inspect-rights",
        "curate-pilot",
        "model-check",
        "model-smoke",
        "integration-smoke",
        "agent-counter-smoke",
        "agent-capability-probes",
        "agent-smoke",
        "run",
        "status",
        "trace",
        "cancel",
        "resume",
        "export",
        "claims",
        "score",
        "reviews",
        "eval",
        "compare",
        "comparison-check",
        "comparison-run",
    }:
        return _library_command(arguments)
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
        print("Fixed comparisons implemented; runtime readiness not checked")
    return 0


def _collect_command(arguments: argparse.Namespace) -> int:
    from research_assistant.acquisition import collect_metadata, collection_directory, load_topic
    from research_assistant.adapters.sources import SourceError

    try:
        settings = load_settings(arguments.settings)
        topic = load_topic(arguments.config)
        root = settings.data_dir / "raw"
        state = asyncio.run(
            collect_metadata(
                topic,
                root,
                limit=arguments.limit,
                api_key=os.environ.get("OPENALEX_API_KEY"),
                retry_uncertain=arguments.retry_uncertain,
            )
        )
        print(
            json.dumps(
                {
                    "collection_id": state.collection_id,
                    "status": state.status,
                    "records": len(state.records),
                    "raw_records_seen": state.raw_records_seen,
                    "request_attempts": state.request_attempts,
                    "issues": len(state.issues),
                    "error": state.last_error,
                    "checkpoint": str(
                        collection_directory(topic, arguments.limit, root) / "collection.json"
                    ),
                },
                sort_keys=True,
            )
        )
        return 1 if state.status == "blocked" else 0
    except ConfigurationError:
        code = "invalid_configuration"
    except SourceError as error:
        code = error.code
    print(json.dumps({"error": code}), file=sys.stderr)
    return (
        2
        if code
        in {"invalid_configuration", "invalid_topic_configuration", "invalid_collection_limit"}
        else 1
    )


def _library_command(arguments: argparse.Namespace) -> int:
    from research_assistant.adapters.model import ModelError
    from research_assistant.adapters.sources import SourceError
    from research_assistant.corpus import freeze_collection
    from research_assistant.retrieval import Retriever, build_index
    from research_assistant.storage import StorageError

    try:
        settings = load_settings(arguments.settings)
        if arguments.command == "modes":
            from research_assistant.execution import public_modes

            print(json.dumps(public_modes(settings), sort_keys=True))
            return 0
        if arguments.command in {"comparison-check", "comparison-run"}:
            from research_assistant.investigate_comparison import (
                ComparisonError,
                check_comparison,
                run_comparison,
            )

            checked = check_comparison(settings, arguments.plan, arguments.manifest)
            if arguments.command == "comparison-check" or checked["status"] != "ready":
                print(json.dumps(checked, sort_keys=True))
                return 0 if checked["status"] == "ready" else 1
            try:
                result = asyncio.run(run_comparison(settings, arguments.plan, arguments.manifest))
                print(json.dumps(result, sort_keys=True))
                return 0 if result["status"] == "completed" else 1
            except ComparisonError as error:
                print(json.dumps({"error": error.code}), file=sys.stderr)
                return 1
        if arguments.command == "eval":
            from research_assistant.evaluation import (
                EvaluationError,
                load_evaluation_plan,
                run_development,
            )
            from research_assistant.workflow import FixedWorkflow

            try:
                summary = asyncio.run(
                    run_development(
                        FixedWorkflow(settings),
                        load_evaluation_plan(arguments.config),
                        "local-user",
                    )
                )
                print(json.dumps(summary, sort_keys=True))
                statuses = summary.get("statuses")
                failed = isinstance(statuses, dict) and bool(statuses.get("failed"))
                return 1 if summary.get("status") == "cancelled" or failed else 0
            except EvaluationError as error:
                print(json.dumps({"error": error.code}), file=sys.stderr)
                return 1
        if arguments.command in {
            "run",
            "status",
            "trace",
            "cancel",
            "resume",
            "export",
            "claims",
            "score",
            "reviews",
            "compare",
        }:
            return _task_command(arguments, settings)
        if arguments.command in {"model-check", "model-smoke"}:
            from research_assistant.model_readiness import check_model, smoke_model

            result = (
                asyncio.run(check_model(settings, arguments.profile))
                if arguments.command == "model-check"
                else asyncio.run(
                    smoke_model(settings, arguments.profile, qualify=arguments.qualify)
                )
            )
            print(json.dumps(result, sort_keys=True))
            return 1 if result.get("status") == "failed" else 0
        if arguments.command == "integration-smoke":
            from research_assistant.integration_readiness import smoke_integration

            result = asyncio.run(smoke_integration(settings, arguments.profile))
            print(json.dumps(result, sort_keys=True))
            return 0 if result.get("status") == "passed" else 1
        if arguments.command == "agent-counter-smoke":
            from research_assistant.agent_readiness import smoke_agent_counter

            result = asyncio.run(
                smoke_agent_counter(
                    settings, arguments.base_profile, arguments.profile, qualify=arguments.qualify
                )
            )
            print(json.dumps(result, sort_keys=True))
            return 0 if result.get("status") == "passed" else 1
        if arguments.command == "agent-capability-probes":
            from research_assistant.agent_capabilities import run_capability_probes

            result = asyncio.run(
                run_capability_probes(
                    settings,
                    arguments.base_profile,
                    arguments.profile,
                    arguments.plan,
                    qualify=arguments.qualify,
                    experiment=arguments.experiment,
                )
            )
            print(json.dumps(result, sort_keys=True))
            return 0 if result["native_gate_passed"] else 1
        if arguments.command == "agent-smoke":
            from research_assistant.agent_check import run_agent_check

            result = asyncio.run(
                run_agent_check(
                    settings,
                    arguments.base_profile,
                    arguments.profile,
                    arguments.plan,
                    arguments.capability_plan,
                    arguments.policy,
                )
            )
            print(json.dumps(result, sort_keys=True))
            return 0 if result["actual_agent_check_passed"] else 1
        if arguments.command == "curate-pilot":
            from research_assistant.curation import curate_collections, load_curation

            curated = curate_collections(settings.data_dir, load_curation(arguments.manifest))
            print(
                json.dumps(
                    {
                        "collection_id": curated.collection_id,
                        "selected_count": curated.selected_count,
                        "excluded_count": len(curated.excluded),
                        "review_status": curated.review_status,
                    },
                    sort_keys=True,
                )
            )
            return 0
        if arguments.command == "inspect-rights":
            from research_assistant.adapters.rights import inspect_rights

            review = asyncio.run(
                inspect_rights(
                    settings.data_dir,
                    arguments.collection,
                    arguments.paper,
                    arguments.pmc,
                    live=arguments.live,
                )
            )
            print(review.model_dump_json())
            return 0 if review.status == "permitted" else 1
        if arguments.command == "import-text":
            from research_assistant.fulltext_import import import_texts, load_import_request

            receipt = asyncio.run(
                import_texts(
                    settings.data_dir,
                    load_import_request(arguments.manifest),
                    live=arguments.live,
                    reparse_cached=arguments.reparse_cached,
                    retry_failed=arguments.retry_failed,
                )
            )
            print(
                json.dumps(
                    {
                        "collection_id": receipt.collection_id,
                        "status": receipt.status,
                        "full_texts": len(receipt.completed),
                        "passages": sum(len(item.parsed.sections) for item in receipt.completed),
                        "request_attempts": receipt.request_attempts,
                        "error": receipt.error,
                        "retries_used": receipt.retries_used,
                        "retry_not_before": (
                            receipt.retry_not_before.isoformat()
                            if receipt.retry_not_before
                            else None
                        ),
                    },
                    sort_keys=True,
                )
            )
            return 0 if receipt.status == "complete" else 1
        if arguments.command == "freeze":
            corpus = freeze_collection(settings.data_dir, arguments.collection)
            result = {
                "corpus_id": corpus.corpus_id,
                "papers": len(corpus.papers),
                "abstracts": sum(item.abstract_available for item in corpus.papers),
                "full_texts": sum(item.full_text_status == "stored" for item in corpus.papers),
                "review_status": "unreviewed_development_snapshot",
            }
        elif arguments.command == "build-index":
            result = build_index(settings.data_dir, arguments.corpus).model_dump(mode="json")
        elif arguments.command == "search":
            hits = Retriever(settings.data_dir).search_papers(
                arguments.corpus, arguments.query, limit=arguments.limit
            )
            result = {"papers": [item.model_dump(mode="json") for item in hits]}
        else:
            if not 1 <= arguments.port <= 65535:
                raise SourceError("invalid_port")
            import uvicorn

            from research_assistant.api import create_app

            uvicorn.run(create_app(settings), host="127.0.0.1", port=arguments.port)
            return 0
        print(json.dumps(result, sort_keys=True))
        return 0
    except ConfigurationError:
        code = "invalid_configuration"
    except (SourceError, StorageError, ModelError) as error:
        code = error.code
    print(json.dumps({"error": code}), file=sys.stderr)
    return 1


def _task_command(arguments: argparse.Namespace, settings: Settings) -> int:
    from pydantic import ValidationError

    from research_assistant.adapters.model import ModelError
    from research_assistant.adapters.sources import SourceError
    from research_assistant.budgets import BudgetError
    from research_assistant.contracts import ResearchFilters, validate_research_request
    from research_assistant.evaluation import (
        EvaluationError,
        compare_recorded,
        material_claims,
        read_recorded_reviews,
        score_recorded,
    )
    from research_assistant.evidence import EvidenceError
    from research_assistant.export import markdown_report
    from research_assistant.storage import StorageError

    owner = "local-user"
    from research_assistant.execution import ResearchWorkflow

    runner = ResearchWorkflow(settings)
    task_id = None
    try:
        if arguments.command == "compare":
            print(
                json.dumps(compare_recorded(runner, tuple(arguments.runs), owner), sort_keys=True)
            )
            return 0
        if arguments.command == "run":
            from research_assistant.coordinate_api import CoordinateService
            from research_assistant.coordinate_contracts import CoordinateSubmission
            from research_assistant.retention import ReportRetentionService

            mode = "coordinate" if arguments.mode == "coordinated" else arguments.mode
            coordinated = CoordinateService(settings)
            if arguments.task is not None:
                task = runner.store.get_task(arguments.task, owner)
                original_mode = (
                    "coordinate" if task.workflow_version == "coordinate-v1" else task.request.mode
                )
                if mode != original_mode:
                    raise StorageError("task_mode_mismatch")
                if task.status != "queued":
                    raise StorageError("task_inactive")
                context = task.execution_context
                if context is None or (context.code_hash, context.lock_hash) != (
                    runner.code_hash,
                    runner.lock_hash,
                ):
                    raise StorageError("checkpoint_incompatible")
                if context.evaluation is not None:
                    raise StorageError("evaluation_task_requires_evaluator")
            elif mode == "coordinate":
                task = coordinated.create(
                    CoordinateSubmission(
                        question=arguments.query,
                        corpus_id=arguments.corpus,
                        worker_count=arguments.workers or 2,
                        filters=ResearchFilters(
                            year_from=arguments.year_from,
                            year_to=arguments.year_to,
                            full_text_only=arguments.full_text_only,
                        ),
                    ),
                    owner,
                    on_admit=ReportRetentionService(
                        settings.data_dir, runner.store
                    ).public_admission,
                )
            else:
                selection = {"paper_ids": tuple(arguments.paper)} if arguments.paper else {}
                request = validate_research_request(
                    {
                        "question": arguments.query,
                        "corpus_id": arguments.corpus,
                        "mode": mode,
                        **selection,
                        "filters": ResearchFilters(
                            year_from=arguments.year_from,
                            year_to=arguments.year_to,
                            full_text_only=arguments.full_text_only,
                        ),
                    }
                )
                task = runner.create_task(
                    request,
                    owner,
                    on_admit=ReportRetentionService(
                        settings.data_dir, runner.store
                    ).public_admission,
                )
            task_id = task.task_id
            report = (
                asyncio.run(coordinated.execute(task_id, owner)).report
                if mode == "coordinate"
                else (asyncio.run(runner.execute(task_id, owner)))
            )
            print(report.model_dump_json())
            return 1 if report.status == "failed" else 0
        task_id = arguments.run
        if arguments.command == "trace":
            _, body = runner.read_trace_document(task_id, owner)
            print(body.decode())
            return 0
        if arguments.command == "claims":
            report = runner.read_report(task_id, owner)
            from research_assistant.contracts import canonical_json, text_sha256

            print(
                json.dumps(
                    {
                        "task_id": task_id,
                        "report_hash": text_sha256(canonical_json(report)),
                        "semantic_review": "unreviewed",
                        "material_claims": [
                            item.model_dump(mode="json") for item in material_claims(report)
                        ],
                        "citations": [item.model_dump(mode="json") for item in report.citations],
                    },
                    sort_keys=True,
                )
            )
            return 0
        if arguments.command == "score":
            print(
                json.dumps(
                    score_recorded(runner, task_id, owner, arguments.audits, arguments.review),
                    sort_keys=True,
                )
            )
            return 0
        if arguments.command == "reviews":
            print(json.dumps(read_recorded_reviews(runner, task_id, owner), sort_keys=True))
            return 0
        if arguments.command == "resume":
            report = asyncio.run(runner.resume(task_id, owner))
            print(report.model_dump_json())
            return 1 if report.status == "failed" else 0
        if arguments.command == "cancel":
            task = runner.cancel(task_id, owner)
            print(json.dumps({"task_id": task.task_id, "status": task.status}))
            return 0
        if arguments.command == "export":
            if arguments.format == "bundle":
                print(runner.export_bundle(task_id, owner).model_dump_json())
                return 0
            task = runner.store.get_task(task_id, owner)
            report = runner.read_report(task_id, owner)
            print(
                markdown_report(
                    report,
                    task,
                    runner.ledger.usage(task_id, owner),
                    runner.read_provenance(task_id, owner),
                ),
                end="",
            )
            return 0
        print(json.dumps(runner.inspect(task_id, owner), sort_keys=True))
        return 0
    except ValidationError:
        code = "invalid_request"
    except (
        SourceError,
        StorageError,
        BudgetError,
        ModelError,
        EvidenceError,
        EvaluationError,
    ) as error:
        code = error.code
    except KeyboardInterrupt:
        code = "cancelled"
    print(json.dumps({"error": code, "task_id": task_id}), file=sys.stderr)
    return 2 if code == "invalid_request" else 1


def _inspect_bundle(path: Path) -> int:
    from research_assistant.acquisition import read_regular
    from research_assistant.adapters.sources import SourceError
    from research_assistant.evidence import EvidenceError
    from research_assistant.storage import StorageError
    from research_assistant.tracing import PortableRunBundle, verify_bundle

    try:
        raw = read_regular(path, 32 * 1024 * 1024)
        from research_assistant.acquisition import _json_object, _reject_constant

        envelope = json.loads(raw, object_pairs_hook=_json_object, parse_constant=_reject_constant)
        if (
            isinstance(envelope, dict)
            and envelope.get("schema_version") == "coordinate-portable-bundle-v1"
        ):
            from research_assistant.coordinate_artifacts import verify_coordinate_bundle
            from research_assistant.coordinate_contracts import CoordinateBundle

            joined = verify_coordinate_bundle(CoordinateBundle.model_validate_json(raw))
            print(
                json.dumps(
                    {
                        "status": "verified_artifact_consistency",
                        "task_id": joined.report.task_id,
                        "report_status": joined.report.status,
                        "semantic_review": "unreviewed",
                        "source_verification": "embedded_supplied_bytes_and_source_identities_only",
                    },
                    sort_keys=True,
                )
            )
            return 0
        if len(raw) > 16 * 1024 * 1024:
            raise ValueError("legacy_bundle_capacity")
        bundle = PortableRunBundle.model_validate_json(raw)
        report = verify_bundle(bundle)
        print(
            json.dumps(
                {
                    "status": "verified_artifact_consistency",
                    "task_id": report.task_id,
                    "report_status": report.status,
                    "semantic_review": report.semantic_review,
                    "source_verification": bundle.source_verification,
                },
                sort_keys=True,
            )
        )
        return 0
    except (SourceError, StorageError, ValueError, EvidenceError):
        print(json.dumps({"error": "invalid_bundle"}), file=sys.stderr)
        return 1


def _coordinate_command(arguments: argparse.Namespace) -> int:
    from research_assistant.adapters.model import ModelError
    from research_assistant.budgets import BudgetError
    from research_assistant.coordinate_api import CoordinateService
    from research_assistant.coordinate_contracts import CoordinateSubmission
    from research_assistant.evidence import EvidenceError
    from research_assistant.retention import ReportRetentionService
    from research_assistant.storage import StorageError

    try:
        service = CoordinateService(load_settings(arguments.settings))
        action = arguments.coordinate_action
        owner = "local-user"
        if action == "availability":
            result = service.availability()
        elif action == "create":
            task = service.create(
                CoordinateSubmission(
                    question=arguments.question,
                    corpus_id=arguments.corpus,
                    worker_count=arguments.workers,
                ),
                owner,
                on_admit=ReportRetentionService(
                    service.settings.data_dir, service.store
                ).public_admission,
            )
            joined = asyncio.run(service.execute(task.task_id, owner))
            result = joined.model_dump(mode="json")
        elif action == "status":
            result = service.inspect(arguments.task, owner)
        elif action == "trace":
            result = service.trace(arguments.task, owner)
        elif action == "cancel":
            result = service.cancel(arguments.task, owner).model_dump(mode="json")
        elif action == "resume":
            result = asyncio.run(service.execute(arguments.task, owner, resume=True)).model_dump(
                mode="json"
            )
        elif action == "export":
            body = (
                service.export_bundle(arguments.task, owner).model_dump_json()
                if arguments.format == "bundle"
                else service.markdown(arguments.task, owner)
            )
            if arguments.output is not None:
                arguments.output.write_text(body, encoding="utf-8")
            else:
                print(body)
            return 0
        else:
            raise ValueError("unknown_coordinate_command")
        print(json.dumps(result, sort_keys=True))
        return 0
    except (
        StorageError,
        ModelError,
        BudgetError,
        EvidenceError,
        ConfigurationError,
        ValueError,
    ) as error:
        print(json.dumps({"error": getattr(error, "code", "invalid_request")}), file=sys.stderr)
        return 1
