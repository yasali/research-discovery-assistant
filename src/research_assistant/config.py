"""Explicit bounded configuration loading; no environment secrets or automatic provisioning."""

import tomllib
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_CONFIG_BYTES = 65_536


class ConfigurationError(ValueError):
    """A safe error code: never echo configuration values or credentials."""

    def __init__(self) -> None:
        super().__init__("invalid_configuration")


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    data_dir: Path = Path("data")
    model_endpoint: str = "http://127.0.0.1:11434"
    model_tag: str = Field(default="qwen3:4b-instruct-2507-q4_K_M", min_length=1, max_length=256)
    expected_model_digest: str = Field(
        default="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0",
        pattern=r"^[0-9a-f]{64}$",
    )

    @field_validator("model_endpoint")
    @classmethod
    def local_model_only(cls, value: str) -> str:
        endpoint = urlsplit(value)
        if (
            endpoint.scheme != "http"
            or endpoint.hostname not in {"127.0.0.1", "::1"}
            or endpoint.username is not None
            or endpoint.password is not None
            or endpoint.path not in {"", "/"}
            or endpoint.query
            or endpoint.fragment
            or (endpoint.port is not None and not 1 <= endpoint.port <= 65_535)
        ):
            raise ValueError("local model endpoint required")
        return value.rstrip("/")

    @field_validator("model_tag")
    @classmethod
    def nonblank_tag(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("model tag required")
        return value.strip()

    @field_validator("data_dir")
    @classmethod
    def bounded_path(cls, value: Path) -> Path:
        if not str(value).strip() or len(str(value)) > 4096:
            raise ValueError("invalid data path")
        return value


def load_settings(path: Path | None = None) -> Settings:
    """Read only an explicit TOML file; resolve its relative paths without creating them."""
    if path is None:
        return Settings()
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_CONFIG_BYTES + 1)
        if len(raw) > MAX_CONFIG_BYTES:
            raise ValueError("config size")
        data = tomllib.loads(raw.decode("utf-8"))
        if "data_dir" in data:
            value = data["data_dir"]
            if not isinstance(value, str) or not value.strip() or len(value) > 4096:
                raise ValueError("data path")
            directory = Path(value)
            if not directory.is_absolute():
                directory = path.absolute().parent / directory
            data["data_dir"] = directory.resolve()
        return Settings.model_validate(data)
    except (OSError, UnicodeError, ValueError):
        raise ConfigurationError() from None
