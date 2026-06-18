from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from typing import AsyncIterator

from app.core.errors import JobNotFoundError
from app.core.events import JobEvent, JobEventType, JobRecord, JobStatus, TERMINAL_EVENT_TYPES


class InMemoryJobEventSink:
    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._events: dict[str, list[JobEvent]] = defaultdict(list)
        self._subscribers: dict[str, list[asyncio.Queue[JobEvent]]] = defaultdict(list)
        self._lock = asyncio.Lock()

    async def create_job(self, job_id: str, prompt: str) -> JobRecord:
        async with self._lock:
            record = JobRecord(job_id=job_id, prompt=prompt)
            self._jobs[job_id] = record
            return record

    async def get_job(self, job_id: str) -> JobRecord:
        record = self._jobs.get(job_id)
        if record is None:
            raise JobNotFoundError(f"Unknown job id: {job_id}")
        return record

    async def list_jobs(self) -> list[JobRecord]:
        return sorted(self._jobs.values(), key=lambda item: item.created_at, reverse=True)

    async def append_event(self, event: JobEvent) -> JobEvent:
        self._events[event.job_id].append(event)
        record = await self.get_job(event.job_id)
        record.updated_at = datetime.now(timezone.utc)
        if event.type == JobEventType.job_failed:
            record.status = JobStatus.failed
            record.error = event.message
        elif event.type == JobEventType.job_succeeded:
            record.status = JobStatus.succeeded
        elif event.type == JobEventType.job_created:
            record.status = JobStatus.queued
        else:
            record.status = JobStatus.running

        for queue in list(self._subscribers[event.job_id]):
            queue.put_nowait(event)
        return event

    async def add_artifact(self, job_id: str, artifact_path: str) -> None:
        record = await self.get_job(job_id)
        record.artifacts.append(artifact_path)
        record.updated_at = datetime.now(timezone.utc)

    async def history(self, job_id: str) -> list[JobEvent]:
        await self.get_job(job_id)
        return list(self._events.get(job_id, []))

    async def subscribe(self, job_id: str, *, last_event_id: str | None = None) -> AsyncIterator[JobEvent]:
        await self.get_job(job_id)
        queue: asyncio.Queue[JobEvent] = asyncio.Queue()
        self._subscribers[job_id].append(queue)
        try:
            history = self._events.get(job_id, [])
            should_yield = last_event_id is None
            for event in history:
                if should_yield:
                    yield event
                    if event.type in TERMINAL_EVENT_TYPES:
                        return
                elif event.id == last_event_id:
                    should_yield = True
            while True:
                event = await queue.get()
                yield event
                if event.type in TERMINAL_EVENT_TYPES:
                    break
        finally:
            self._subscribers[job_id].remove(queue)
