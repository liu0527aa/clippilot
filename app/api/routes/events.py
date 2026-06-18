from __future__ import annotations

from fastapi import APIRouter, Depends, Header
from fastapi.responses import StreamingResponse

from app.api.deps import get_event_sink
from app.core.events import format_sse_event
from app.infrastructure.events.event_sink import InMemoryJobEventSink

router = APIRouter(prefix='/jobs', tags=['events'])


@router.get('/{job_id}/events')
async def stream_job_events(
    job_id: str,
    event_sink: InMemoryJobEventSink = Depends(get_event_sink),
    last_event_id: str | None = Header(default=None, alias='Last-Event-ID'),
) -> StreamingResponse:
    await event_sink.get_job(job_id)

    async def generate():
        async for event in event_sink.subscribe(job_id, last_event_id=last_event_id):
            yield format_sse_event(event)

    return StreamingResponse(generate(), media_type='text/event-stream')
