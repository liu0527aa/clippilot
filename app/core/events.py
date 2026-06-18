from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class JobStatus(str, Enum):
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"


class JobEventType(str, Enum):
    job_created = "job_created"
    stage_started = "stage_started"
    stage_completed = "stage_completed"
    insight = "insight"
    artifact_created = "artifact_created"
    job_succeeded = "job_succeeded"
    job_failed = "job_failed"


TERMINAL_EVENT_TYPES = {JobEventType.job_succeeded, JobEventType.job_failed}


class JobEvent(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    job_id: str
    type: JobEventType
    stage: str
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(extra="forbid")


class JobRecord(BaseModel):
    job_id: str
    prompt: str
    status: JobStatus = JobStatus.queued
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    error: str | None = None
    artifacts: list[str] = Field(default_factory=list)



def format_sse_event(event: JobEvent) -> str:
    payload = event.model_dump_json()
    return f"id: {event.id}\nevent: {event.type.value}\ndata: {payload}\n\n"
