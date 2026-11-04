"""Read-only packaged source fingerprints; no application storage or provider imports."""

import hashlib
import os
import stat
import sys
from pathlib import Path


class CodeIdentityError(RuntimeError):
    pass


def _read(path: Path, maximum: int) -> bytes:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > maximum:
                raise OSError()
            body = stream.read(maximum + 1)
            if len(body) != info.st_size or len(body) > maximum:
                raise OSError()
            return body
    except OSError:
        raise CodeIdentityError("code_identity_unavailable") from None


def package_hash() -> str:
    package = Path(__file__).parent.resolve()
    paths = [
        path
        for path in sorted(package.rglob("*"))
        if path.suffix in {".py", ".html", ".css", ".js"} and path.is_file()
    ]
    if not paths or len(paths) > 512:
        raise CodeIdentityError("code_identity_unavailable")
    hashes = []
    for path in paths:
        if not path.resolve().is_relative_to(package):
            raise CodeIdentityError("code_identity_unavailable")
        hashes.append(
            path.relative_to(package).as_posix()
            + hashlib.sha256(_read(path, 2 * 1024 * 1024)).hexdigest()
        )
    return hashlib.sha256("".join(hashes).encode()).hexdigest()


def lock_hash() -> str | None:
    lock = Path(__file__).resolve().parent.parent.parent / "uv.lock"
    if not lock.is_file():
        lock = Path(sys.prefix) / "share" / "research-discovery-assistant" / "uv.lock"
    return hashlib.sha256(_read(lock, 4 * 1024 * 1024)).hexdigest() if lock.is_file() else None


def default_model_profile() -> Path:
    source = Path(__file__).resolve().parent.parent.parent / "configs" / "model-profile.json"
    if source.is_file():
        return source
    return Path(sys.prefix) / "share" / "research-discovery-assistant" / "model-profile.json"


def default_agent_profile() -> Path:
    source = Path(__file__).resolve().parent.parent.parent / "configs" / "agent-profile.json"
    if source.is_file():
        return source
    return Path(sys.prefix) / "share" / "research-discovery-assistant" / "agent-profile.json"


def default_capability_plan() -> Path:
    name = "agent-capability-probes.json"
    source = Path(__file__).resolve().parent.parent.parent / "configs" / name
    if source.is_file():
        return source
    return Path(sys.prefix) / "share" / "research-discovery-assistant" / name


def default_agent_check_plan() -> Path:
    name = "agent-runtime-check.json"
    source = Path(__file__).resolve().parent.parent.parent / "configs" / name
    return (
        source
        if source.is_file()
        else Path(sys.prefix) / "share" / "research-discovery-assistant" / name
    )


def default_agent_policy() -> Path:
    name = "agent-query-copy-experiment.json"
    source = Path(__file__).resolve().parent.parent.parent / "configs" / name
    return (
        source
        if source.is_file()
        else Path(sys.prefix) / "share" / "research-discovery-assistant" / name
    )


def default_required_gaps_profile() -> Path:
    name = "agent-synthesis-required-gaps-profile.json"
    source = Path(__file__).resolve().parent.parent.parent / "configs" / name
    return (
        source
        if source.is_file()
        else Path(sys.prefix) / "share/research-discovery-assistant" / name
    )
