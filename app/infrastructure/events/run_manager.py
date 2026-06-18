from __future__ import annotations

import asyncio
import logging
from typing import Any
from uuid import uuid4

from app.agents.contracts import ClipPilotJobRequest
from app.agents.graph import ClipPilotWorkflow
from app.core.events import JobEvent, JobEventType
from app.infrastructure.events.event_sink import InMemoryJobEventSink

logger = logging.getLogger(__name__)


class JobRunManager:
    def __init__(self, *, event_sink: InMemoryJobEventSink, workflow: ClipPilotWorkflow) -> None:
        self.event_sink = event_sink
        self.workflow = workflow
        self._tasks: dict[str, asyncio.Task[Any]] = {}

    async def start_job(self, request: ClipPilotJobRequest) -> str:
        job_id = str(uuid4())
        await self.event_sink.create_job(job_id, request.prompt)
        await self.event_sink.append_event(
            JobEvent(
                job_id=job_id,
                type=JobEventType.job_created,
                stage="job",
                message="ClipPilot job created.",
                data={"prompt": request.prompt, "target_platform": request.target_platform},
            )
        )
        task = asyncio.create_task(self._execute(job_id, request), name=f"clippilot-job-{job_id}")
        self._tasks[job_id] = task
        return job_id

    async def _execute(self, job_id: str, request: ClipPilotJobRequest) -> None:
        try:
            await self.workflow.run(job_id=job_id, request=request)
        except Exception as exc:  # pragma: no cover
            logger.exception("ClipPilot job %s failed", job_id)
            await self.event_sink.append_event(
                JobEvent(
                    job_id=job_id,
                    type=JobEventType.job_failed,
                    stage="job",
                    message=str(exc),
                    data={"error": type(exc).__name__},
                )
            )
        finally:
            self._tasks.pop(job_id, None)
