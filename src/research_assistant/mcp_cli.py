"""Public host-bound frozen stdio session; no inference, acquisition or automatic provisioning."""

import argparse
import asyncio
import json
import sys

from research_assistant.adapters.sources import SourceError
from research_assistant.config import ConfigurationError, load_settings
from research_assistant.contracts import ResearchRequest, RootLimits
from research_assistant.research_tools import ResearchTools, ToolContext
from research_assistant.storage import ACTIVE, StorageError
from research_assistant.workflow import FixedWorkflow, _exclusive_task


def execute(arguments: argparse.Namespace) -> int:
    from research_assistant.mcp_tools import _serve

    try:
        settings = load_settings(arguments.settings)
        workflow = FixedWorkflow(settings)
        # Explicit command alone creates this original internal root; ordinary reads/help do not.
        # No public-report retention eligibility, model adapter, migration or source fetch is added.
        task = workflow.create_task(
            ResearchRequest(
                question="Read-only frozen MCP tool session", corpus_id=arguments.corpus
            ),
            "local-user",
            limits=RootLimits(max_model_calls=0),
        )
        with _exclusive_task(workflow.directory(task.task_id) / "execution.lock"):
            task = workflow.store.claim_task(task.task_id, task.owner_id)
            service = ResearchTools(
                settings.data_dir,
                ToolContext(
                    task_id=task.task_id, owner_id=task.owner_id, corpus_id=task.request.corpus_id
                ),
            )
            print(
                json.dumps(
                    {
                        "task_id": task.task_id,
                        "mode": "read_only_mcp",
                        "limits": task.limits.model_dump(mode="json"),
                        "model_dispatch": False,
                    }
                ),
                file=sys.stderr,
                flush=True,
            )
            try:
                asyncio.run(_serve(service))
            finally:
                if workflow.store.get_task(task.task_id, task.owner_id).status in ACTIVE:
                    workflow.store.transition_task(
                        task.task_id, task.owner_id, "cancelled", code="mcp_session_closed"
                    )
        return 0
    except KeyboardInterrupt:
        return 130
    except (
        StorageError,
        SourceError,
        ConfigurationError,
        ValueError,
        OSError,
        TimeoutError,
    ) as error:
        print(json.dumps({"error": getattr(error, "code", "mcp_session_failed")}), file=sys.stderr)
        return 1
