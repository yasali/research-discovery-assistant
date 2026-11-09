"""Checkout-only once-only Coordinate operator; never imported by application commands."""

import argparse
import asyncio
import hashlib
import json
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

import httpx
from sqlalchemy import event

from research_assistant.acquisition import _write_atomic, read_regular
from research_assistant.comparison_manifest import checked_record
from research_assistant.config import Settings, load_settings
from research_assistant.contracts import canonical_json, text_sha256
from research_assistant.coordinate_api import CoordinateService
from research_assistant.coordinate_contracts import CoordinateSubmission
from research_assistant.coordinate_readiness import (
    QUALIFICATION_OWNER,
    CoordinateCase,
    CoordinateDeclaration,
    CoordinateHttp,
    CoordinateIntent,
    CoordinateObservation,
    _current,
    _validate_case,
    publish_coordinate_activation,
    qualification_directory,
)
from research_assistant.public_single import build_supported_runner
from research_assistant.storage import Store
from research_assistant.workflow import _exclusive_task

ROOT = Path(__file__).resolve().parents[1]
OPERATOR = Path(__file__).resolve()


def operator_bytes() -> bytes:
    return read_regular(OPERATOR, 131_072)


def check(settings: Settings, declaration: CoordinateDeclaration) -> None:
    declaration = checked_record(CoordinateDeclaration, canonical_json(declaration).encode())
    if Path.cwd().resolve() != ROOT or settings.data_dir.resolve() != ROOT / "data":
        raise ValueError("coordinate_operator_workspace")
    if text_sha256(operator_bytes().decode()) != declaration.operator_hash:
        raise ValueError("coordinate_operator_changed")
    _current(settings, declaration)


class QualificationHost(CoordinateService):
    def __init__(self, settings: Settings, declaration: CoordinateDeclaration):
        super().__init__(settings)
        self.declaration = declaration

    def _execution(self):
        check(self.settings, self.declaration)
        single = _current(self.settings, self.declaration)
        runner = build_supported_runner(self.settings, single.scope, activation=single)
        if runner.transport is not None:
            raise ValueError("coordinate_injected_transport")
        return runner, single

    def _validate_native_submission(self, submission: CoordinateSubmission, owner_id: str) -> None:
        if owner_id != QUALIFICATION_OWNER or submission not in self.declaration.submissions:
            raise ValueError("coordinate_qualification_owner_or_submission")
        # The only overridden public restriction is a narrower internal diagnostic owner.
        super()._validate_native_submission(submission, "local-user")


def prepare(settings: Settings, declaration: CoordinateDeclaration) -> Path:
    check(settings, declaration)
    root = qualification_directory(settings, declaration)
    if (root / "sequence-start.json").exists() or any(root.glob("intent-*.json")):
        raise ValueError("coordinate_attempt_consumed")
    _write_atomic(root / "declaration.json", canonical_json(declaration).encode(), immutable=True)
    _write_atomic(root / "operator.py", operator_bytes(), immutable=True)
    return root


class HttpGuard:
    def __init__(self, host: QualificationHost, task_id: str):
        self.host, self.task_id = host, task_id
        self.requests: list[dict[str, Any]] = []
        self.denials: list[str] = []

    def admit(self, request: httpx.Request) -> dict[str, Any]:
        check(self.host.settings, self.host.declaration)
        task = self.host.task(self.task_id, QUALIFICATION_OWNER)
        if task.status not in {"running", "resuming"}:
            raise ValueError("coordinate_http_inactive_root")
        self.host.ledger.remaining_seconds(self.task_id, QUALIFICATION_OWNER)
        allowed = {
            ("GET", "/api/version"),
            ("GET", "/api/tags"),
            ("POST", "/api/show"),
            ("POST", "/api/chat"),
        }
        route = request.url.path
        if (
            (request.method, route) not in allowed
            or str(request.url) != self.host.settings.model_endpoint + route
            or request.url.query
            or request.url.userinfo
            or any(
                k in request.headers
                for k in ("authorization", "proxy-authorization", "cookie", "x-api-key")
            )
            or len(self.requests) >= 70
            or len(request.content) > 1_048_576
        ):
            raise ValueError("coordinate_http_denied")
        body = request.content.decode()
        operation = None
        if request.method == "GET" and body:
            raise ValueError("coordinate_get_body")
        if route == "/api/show" and json.loads(body) != {
            "model": self.host.settings.model_tag,
            "verbose": False,
        }:
            raise ValueError("coordinate_show_body")
        if route == "/api/chat":
            wire = json.loads(body)
            if (
                wire.get("model") != self.host.settings.model_tag
                or wire.get("stream") is not False
                or wire.get("think") is not False
                or wire.get("options", {}).get("num_ctx") != 24000
                or wire.get("options", {}).get("num_predict") not in {512, 2048}
            ):
                raise ValueError("coordinate_http_wire_policy")
            with self.host.store.transaction() as db:
                reserved = [
                    r
                    for r in self.host.ledger._reservations(db, self.task_id)
                    if r.kind == "model" and r.state == "reserved"
                ]
            if len(reserved) != 1 or reserved[0].model_identity is None:
                raise ValueError("coordinate_http_no_original_reservation")
            operation = reserved[0].operation_id
            if any(r.get("operation_id") == operation for r in self.requests):
                raise ValueError("coordinate_http_repeat")
        row = dict(
            method=request.method,
            route=route,
            request_json=body,
            request_hash=text_sha256(body),
            operation_id=operation,
            started_at=datetime.now(UTC).isoformat(),
        )
        self.requests.append(row)
        return row

    async def observe(self, original, transport, request):
        try:
            row = self.admit(request)
            response = await original(transport, request)
            # Cache unchanged native bytes for the normal model adapter; never inject a response.
            chunks, size = [], 0
            async for chunk in response.aiter_bytes():
                size += len(chunk)
                if size > 1_048_576:
                    raise ValueError("coordinate_response_size")
                chunks.append(chunk)
            raw = b"".join(chunks)
            response._content = raw
            row.update(
                status=response.status_code,
                response_hash=hashlib.sha256(raw).hexdigest(),
                finished_at=datetime.now(UTC).isoformat(),
                public_completion_json=None,
            )
            self.host.ledger.remaining_seconds(self.task_id, QUALIFICATION_OWNER)
            if response.status_code != 200:
                raise ValueError("coordinate_http_status")
            if request.url.path == "/api/chat":
                value = json.loads(raw)
                from research_assistant.agent_capabilities import _public

                message = _public(value.get("message"))
                public = {
                    key: value[key]
                    for key in ("model", "done", "done_reason", "prompt_eval_count", "eval_count")
                }
                public["message"] = message.model_dump(
                    mode="json", exclude={"thinking", "reasoning_content"}
                )
                row["public_completion_json"] = json.dumps(
                    public, sort_keys=True, separators=(",", ":")
                )
            CoordinateHttp.model_validate_json(json.dumps(row))
            return response
        except BaseException:
            self.denials.append("coordinate_http_observation_failed")
            raise


async def sequence(run_case) -> str:
    for number in (1, 2):
        if await run_case(number) != "passed":
            return "failed"
    return "passed"


async def execute(settings: Settings, declaration: CoordinateDeclaration) -> dict[str, Any]:
    check(settings, declaration)
    root = qualification_directory(settings, declaration)
    if read_regular(root / "declaration.json", 16_384) != canonical_json(declaration).encode():
        raise ValueError("coordinate_not_prepared")
    if read_regular(root / "operator.py", 131_072) != operator_bytes():
        raise ValueError("coordinate_not_prepared")
    with _exclusive_task(root / "sequence.lock"):
        if (root / "sequence-start.json").exists() or any(root.glob("intent-*.json")):
            raise ValueError("coordinate_attempt_consumed")
        _write_atomic(
            root / "sequence-start.json",
            json.dumps(
                {
                    "declaration_hash": declaration.identity_hash,
                    "started_at": datetime.now(UTC).isoformat(),
                    "operator_hash": declaration.operator_hash,
                },
                sort_keys=True,
            ).encode(),
            immutable=True,
        )
        state: dict[str, Any] = dict(
            schema_version="coordinate-qualification-result-v1",
            declaration_hash=declaration.identity_hash,
            status="running",
            cases=[dict(case=n, status="unstarted") for n in (1, 2)],
            activation_performed=False,
        )
        host = QualificationHost(settings, declaration)

        def persist() -> None:
            _write_atomic(root / "result.json", json.dumps(state, sort_keys=True).encode())

        async def run_case(number: int) -> str:
            row = state["cases"][number - 1]
            intent = CoordinateIntent(
                schema_version="coordinate-qualification-intent-v1",
                declaration_hash=declaration.identity_hash,
                case=number,
                started_at=datetime.now(UTC),
            )
            _write_atomic(
                root / f"intent-{number}.json", canonical_json(intent).encode(), immutable=True
            )
            row["status"] = "started"
            persist()
            guard = None
            try:
                task = host.create(declaration.submissions[number - 1], QUALIFICATION_OWNER)
                row["task_id"] = task.task_id
                persist()
                guard = HttpGuard(host, task.task_id)
                original = httpx.AsyncHTTPTransport.handle_async_request

                async def observed(transport, request):
                    return await guard.observe(original, transport, request)

                with patch.object(httpx.AsyncHTTPTransport, "handle_async_request", observed):
                    await host.execute(task.task_id, QUALIFICATION_OWNER)
                bundle = host.export_bundle(task.task_id, QUALIFICATION_OWNER)
                observation = CoordinateObservation(
                    schema_version="coordinate-qualification-observation-v1",
                    evidence_kind="actual_local_model",
                    backend="native_async_http_transport",
                    declaration_hash=declaration.identity_hash,
                    operator_hash=declaration.operator_hash,
                    case=number,
                    task_id=task.task_id,
                    started_at=intent.started_at,
                    finished_at=datetime.now(UTC),
                    model_endpoint=settings.model_endpoint,
                    requests=tuple(
                        CoordinateHttp.model_validate_json(json.dumps(r)) for r in guard.requests
                    ),
                )
                case = CoordinateCase(
                    schema_version="coordinate-qualification-case-v1",
                    intent=intent,
                    observation=observation,
                    bundle=bundle,
                )
                _write_atomic(
                    root / f"case-{number}.json", canonical_json(case).encode(), immutable=True
                )
                _validate_case(settings, declaration, case, number, _current(settings, declaration))
                if guard.denials:
                    raise ValueError("coordinate_guard_denial")
                row.update(
                    status="passed",
                    case_hash=case.identity_hash,
                    usage=bundle.provenance.usage.model_dump(mode="json"),
                )
            except (Exception, asyncio.CancelledError):
                row["status"] = "failed"
                if row.get("task_id"):
                    row["usage"] = host.ledger.usage(
                        row["task_id"], QUALIFICATION_OWNER
                    ).model_dump(mode="json")
                if guard is not None:
                    row["requests"] = guard.requests
                    row["denials"] = guard.denials
                persist()
                return "failed"
            finally:
                persist()
            return row["status"]

        persist()
        try:
            async with asyncio.timeout(240):
                state["status"] = await sequence(run_case)
        except (Exception, asyncio.CancelledError):
            state["status"] = "failed"
        finally:
            state["finished_at"] = datetime.now(UTC).isoformat()
            persist()
        return state


def cases(settings: Settings, declaration: CoordinateDeclaration) -> tuple[CoordinateCase, ...]:
    root = qualification_directory(settings, declaration)
    result = json.loads(read_regular(root / "result.json", 4 * 1024 * 1024))
    if (
        result.get("declaration_hash") != declaration.identity_hash
        or result.get("status") != "passed"
    ):
        raise ValueError("coordinate_sequence_not_passed")
    saved = tuple(
        checked_record(CoordinateCase, read_regular(root / f"case-{n}.json", 40 * 1024 * 1024))
        for n in (1, 2)
    )
    if [r.get("case") for r in result["cases"]] != [1, 2] or any(
        r.get("status") != "passed" or r.get("case_hash") != c.identity_hash
        for r, c in zip(result["cases"], saved, strict=True)
    ):
        raise ValueError("coordinate_sequence_case_binding")
    for n, case in enumerate(saved, 1):
        _validate_case(settings, declaration, case, n, _current(settings, declaration))
    return saved


@contextmanager
def read_only_journals():
    original = Store.__init__

    def readonly(store, path):
        original(store, path)
        event.listen(store.engine, "connect", lambda db, _: db.execute("PRAGMA query_only=ON"))

    with patch.object(Store, "__init__", readonly):
        yield


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "prepare", "execute", "audit", "publish"))
    parser.add_argument("--declaration", type=Path, required=True)
    parser.add_argument("--settings", type=Path, required=True)
    args = parser.parse_args()
    declaration = checked_record(CoordinateDeclaration, read_regular(args.declaration, 16_384))
    settings = load_settings(args.settings)
    check(settings, declaration)
    if args.command == "prepare":
        result = {"prepared": str(prepare(settings, declaration)), "inference": False}
    elif args.command == "execute":
        result = asyncio.run(execute(settings, declaration))
    elif args.command == "publish":
        with read_only_journals():
            proof = publish_coordinate_activation(
                settings, declaration, operator_bytes(), cases(settings, declaration)
            )
        result = {"proof_hash": proof.identity_hash, "inference": False}
    elif args.command == "audit":
        with read_only_journals():
            result = {
                "case_hashes": [c.identity_hash for c in cases(settings, declaration)],
                "inference": False,
            }
    else:
        result = {"declaration_hash": declaration.identity_hash, "inference": False}
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
