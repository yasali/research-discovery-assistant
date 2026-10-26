"""Explicit local protocol smoke only; default pytest excludes actual model inference."""

import os
from pathlib import Path

import pytest

from research_assistant.config import Settings
from research_assistant.model_readiness import smoke_model


@pytest.mark.real_model
@pytest.mark.asyncio
async def test_explicit_public_model_protocol() -> None:
    if os.environ.get("RDA_RUN_MODEL_SMOKE") != "1":
        pytest.skip("Set RDA_RUN_MODEL_SMOKE=1 for the explicit two-probe local inference check")
    report = await smoke_model(Settings(), Path("configs/model-profile.json"), qualify=False)
    assert report["status"] == "passed"
    assert report["purpose"] == "protocol_and_accounting_only_not_research_quality"
