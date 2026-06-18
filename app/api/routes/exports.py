from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.api.deps import get_event_sink
from app.infrastructure.events.event_sink import InMemoryJobEventSink

router = APIRouter(prefix='/exports', tags=['exports'])


@router.get('/{job_id}')
async def get_export_package(job_id: str, event_sink: InMemoryJobEventSink = Depends(get_event_sink)) -> dict[str, object]:
    events = await event_sink.history(job_id)
    terminal = next((event for event in reversed(events) if event.type.value == 'job_succeeded'), None)
    if terminal is None:
        raise HTTPException(status_code=404, detail='Export package is not ready yet')
    return terminal.data


@router.get('/{job_id}/download/{filename}')
async def download_export(job_id: str, filename: str, event_sink: InMemoryJobEventSink = Depends(get_event_sink)) -> FileResponse:
    record = await event_sink.get_job(job_id)
    for artifact_path in record.artifacts:
        path = Path(artifact_path).resolve()
        if path.name == filename and path.is_file():
            return FileResponse(path, filename=path.name)
    raise HTTPException(status_code=404, detail='Artifact not found')
