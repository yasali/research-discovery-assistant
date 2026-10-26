"""Fixed service routes, public-IP pinning and bounded TLS downloads with no hidden retries."""

import asyncio
import ipaddress
import math
import re
import socket
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import TYPE_CHECKING, Literal

import httpx

if TYPE_CHECKING:
    from research_assistant.adapters.fulltext import PermittedText

Service = Literal["openalex", "pmc_bioc", "pmc_rights"]
Resolver = Callable[[str], Awaitable[tuple[str, ...]]]
HOSTS = {
    "openalex": "api.openalex.org",
    "pmc_bioc": "www.ncbi.nlm.nih.gov",
    "pmc_rights": "pmc.ncbi.nlm.nih.gov",
}


def _retry_delay(value: str) -> float | None:
    try:
        if value.isdigit():
            delay = float(value)
        else:
            instant = parsedate_to_datetime(value)
            if instant.utcoffset() is None:
                instant = instant.replace(tzinfo=UTC)
            delay = max(0.0, (instant - datetime.now(UTC)).total_seconds())
        return delay if math.isfinite(delay) and 0 <= delay <= 31_536_000 else None
    except (ValueError, TypeError, OverflowError):
        return None


class SourceError(RuntimeError):
    def __init__(self, code: str, *, retryable: bool = False, retry_after: float | None = None):
        self.code = code
        self.retryable = retryable
        self.retry_after = retry_after
        super().__init__(code)


async def resolve_public(host: str) -> tuple[str, ...]:
    records = await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    return tuple(dict.fromkeys(str(record[4][0]) for record in records))


class SafeFetcher:
    def __init__(
        self,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        resolver: Resolver = resolve_public,
        timeout_seconds: float = 10.0,
        max_bytes: int = 20 * 1024 * 1024,
    ) -> None:
        if not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 60:
            raise ValueError("invalid source timeout")
        if type(max_bytes) is not int or not 0 < max_bytes <= 20 * 1024 * 1024:
            raise ValueError("invalid source byte bound")
        self.transport = transport
        self.resolver = resolver
        self.timeout_seconds = timeout_seconds
        self.max_bytes = max_bytes

    async def get(
        self,
        service: Service,
        path: str,
        *,
        params: dict[str, str] | None = None,
        api_key: str | None = None,
    ) -> bytes:
        if service not in HOSTS:
            raise SourceError("unsupported_source")
        if service == "openalex":
            if not re.fullmatch(r"/works(?:/W[0-9]+)?", path):
                raise SourceError("unsupported_source_route")
            allowed = {"search", "filter", "per_page", "cursor", "select", "sort"}
        elif service == "pmc_rights":
            if (
                path != "/api/oai/v1/mh/"
                or params is None
                or params.get("verb") != "GetRecord"
                or params.get("metadataPrefix") != "pmc_fm"
                or not re.fullmatch(
                    r"oai:pubmedcentral\.nih\.gov:[1-9][0-9]*", params.get("identifier", "")
                )
            ):
                raise SourceError("unsupported_source_route")
            allowed = {"verb", "identifier", "metadataPrefix"}
        else:
            if not re.fullmatch(
                r"/research/bionlp/RESTful/pmcoa.cgi/BioC_xml/PMC[1-9][0-9]*/unicode", path
            ):
                raise SourceError("unsupported_source_route")
            allowed = set()
        if params and (
            set(params) - allowed
            or any(not isinstance(value, str) or len(value) > 8192 for value in params.values())
        ):
            raise SourceError("invalid_source_parameters")
        if api_key is not None and (
            service != "openalex"
            or not api_key
            or len(api_key) > 4096
            or any(not 33 <= ord(char) <= 126 for char in api_key)
        ):
            raise SourceError("invalid_source_credentials")
        host = HOSTS[service]
        limit = min(self.max_bytes, 4 * 1024 * 1024 if service != "pmc_bioc" else self.max_bytes)
        headers = {"Host": host, "Accept-Encoding": "identity"}
        if api_key is not None:
            headers["Authorization"] = f"Bearer {api_key}"
        try:
            async with asyncio.timeout(self.timeout_seconds):
                addresses = await self.resolver(host)
                if not addresses or any(
                    not ipaddress.ip_address(value).is_global for value in addresses
                ):
                    raise SourceError("source_destination_denied")
                address = sorted(addresses, key=lambda value: ipaddress.ip_address(value).version)[
                    0
                ]
                target = httpx.URL(f"https://{host}{path}").copy_with(host=address)
                async with httpx.AsyncClient(
                    transport=self.transport,
                    timeout=self.timeout_seconds,
                    follow_redirects=False,
                    trust_env=False,
                ) as client:
                    async with client.stream(
                        "GET",
                        target,
                        params=params,
                        headers=headers,
                        extensions={"sni_hostname": host},
                    ) as response:
                        status = response.status_code
                        if 300 <= status < 400:
                            raise SourceError("redirect_not_permitted")
                        if status == 429:
                            value = response.headers.get("retry-after", "")
                            delay = _retry_delay(value) if value else None
                            raise SourceError(
                                "rate_limited",
                                retryable=not value or delay is not None,
                                retry_after=delay,
                            )
                        if status in {401, 403}:
                            raise SourceError("source_access_denied")
                        if status == 404:
                            raise SourceError("source_unavailable")
                        if status >= 500:
                            raise SourceError("source_server_error", retryable=True)
                        if status != 200:
                            raise SourceError("source_response_rejected")
                        content_type = (
                            response.headers.get("content-type", "").split(";")[0].strip().lower()
                        )
                        accepted = (
                            {"application/json"}
                            if service == "openalex"
                            else {"application/xml", "text/xml"}
                        )
                        if content_type not in accepted:
                            raise SourceError("unsupported_content_type")
                        if (
                            response.headers.get("content-encoding", "identity").lower()
                            != "identity"
                        ):
                            raise SourceError("unsupported_content_encoding")
                        size = response.headers.get("content-length")
                        if size is not None and (not size.isdigit() or int(size) > limit):
                            raise SourceError("source_too_large")
                        body = bytearray()
                        async for part in response.aiter_bytes(chunk_size=65_536):
                            if len(body) + len(part) > limit:
                                raise SourceError("source_too_large")
                            body.extend(part)
                        if api_key is not None and api_key.encode() in body:
                            raise SourceError("credential_echo_rejected")
                        return bytes(body)
        except (TimeoutError, httpx.TimeoutException):
            raise SourceError("source_timeout", retryable=True) from None
        except (httpx.HTTPError, OSError):
            raise SourceError("source_transport_error", retryable=True) from None
        except ValueError:
            raise SourceError("source_destination_denied") from None

    async def fetch_permitted_text(
        self, permission: "PermittedText", *, live: bool
    ) -> bytes | None:
        if not live:
            return None
        from research_assistant.adapters.fulltext import PermittedText

        permission = PermittedText.model_validate(permission)
        return await self.get(
            "pmc_bioc",
            f"/research/bionlp/RESTful/pmcoa.cgi/BioC_xml/{permission.pmc_id}/unicode",
        )
