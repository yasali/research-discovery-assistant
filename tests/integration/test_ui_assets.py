"""Delivered markup/assets must stay coherent across browser cache generations."""

import hashlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from research_assistant.api import create_app
from research_assistant.config import Settings


class Markup(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.assets: list[str] = []
        self.icons: list[dict[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        target = values.get("src") if tag == "script" else values.get("href")
        if tag in {"script", "link"} and target and target.startswith("/static/"):
            self.assets.append(target)
        if tag == "svg":
            self.icons.append(values)


@pytest.mark.asyncio
async def test_delivered_assets_have_matching_content_versions(tmp_path: Path) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(Settings(data_dir=tmp_path / "absent"))),
        base_url="http://127.0.0.1:8003",
    ) as client:
        markup = Markup()
        markup.feed((await client.get("/")).text)
        assert len(markup.assets) >= 4
        for target in markup.assets:
            response = await client.get(target)
            assert response.status_code == 200
            version = parse_qs(urlsplit(target).query).get("v")
            assert version == [hashlib.sha256(response.content).hexdigest()[:12]], target
    assert not (tmp_path / "absent").exists()


@pytest.mark.asyncio
async def test_inline_icons_remain_bounded_without_styles(tmp_path: Path) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(Settings(data_dir=tmp_path / "absent"))),
        base_url="http://127.0.0.1:8003",
    ) as client:
        markup = Markup()
        markup.feed((await client.get("/")).text)
    assert markup.icons
    for icon in markup.icons:
        assert 0 < int(icon.get("width") or "0") <= 64
        assert 0 < int(icon.get("height") or "0") <= 64
