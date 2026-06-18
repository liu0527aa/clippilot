from __future__ import annotations

from fastapi import APIRouter, Depends

from app.agents.contracts import ClipPilotJobRequest, ClipPilotJobResponse
from app.api.deps import get_event_sink, get_run_manager
from app.infrastructure.events.event_sink import InMemoryJobEventSink
from app.infrastructure.events.run_manager import JobRunManager

router = APIRouter(prefix='/jobs', tags=['jobs'])


@router.post('', response_model=ClipPilotJobResponse)
async def create_job(request: ClipPilotJobRequest, run_manager: JobRunManager = Depends(get_run_manager)) -> ClipPilotJobResponse:
    job_id = await run_manager.start_job(request)
    return ClipPilotJobResponse(job_id=job_id, status='queued')


@router.get('')
async def list_jobs(event_sink: InMemoryJobEventSink = Depends(get_event_sink)) -> list[dict[str, object]]:
    jobs = await event_sink.list_jobs()
    return [item.model_dump(mode='json') for item in jobs]


@router.get('/{job_id}')
async def get_job(job_id: str, event_sink: InMemoryJobEventSink = Depends(get_event_sink)) -> dict[str, object]:
    job = await event_sink.get_job(job_id)
    return job.model_dump(mode='json')
