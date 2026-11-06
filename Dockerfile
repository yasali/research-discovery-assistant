# Exact public multi-platform manifests verified on 2026-10-27.
FROM ghcr.io/astral-sh/uv@sha256:e85be844203885286c60ffad8a858d48afb6c5a5c237ca0e67f12e74b8f174b1 AS uv
# python:3.12.14-slim-bookworm
FROM python@sha256:392307d22300de8b5986851a12d9176dfc0fc073e65bf6523ebd7dcbeb23564e
COPY --from=uv /uv /uvx /usr/local/bin/
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock .python-version README.md ./
COPY configs/model-profile.json configs/agent-profile.json configs/agent-findings-profile.json configs/agent-synthesis-profile.json configs/agent-synthesis-limits-profile.json configs/agent-synthesis-gaps-profile.json configs/agent-synthesis-required-gaps-profile.json configs/agent-capability-probes.json configs/agent-id-copy-experiment.json configs/agent-query-copy-experiment.json configs/agent-runtime-check.json configs/comparison-public-fixtures.json ./configs/
COPY src/research_assistant ./src/research_assistant
RUN uv sync --locked --no-dev --no-editable
ENTRYPOINT ["/app/.venv/bin/research-discovery-assistant"]
CMD ["doctor", "--json"]
