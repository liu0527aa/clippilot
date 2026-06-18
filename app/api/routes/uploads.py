from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, UploadFile

from app.core.config import Settings, get_settings

router = APIRouter(prefix='/uploads', tags=['uploads'])


@router.post('')
async def upload_videos(files: list[UploadFile] = File(...), settings: Settings = Depends(get_settings)) -> list[dict[str, str]]:
    saved = []
    for upload in files:
        file_id = uuid4().hex[:8]
        safe_name = Path(upload.filename or 'video.mp4').name
        path = settings.upload_dir / f"{file_id}__{safe_name}"
        payload = await upload.read()
        path.write_bytes(payload)
        saved.append({'file_id': file_id, 'filename': safe_name, 'path': str(path)})
    return saved


@router.get('')
async def list_uploads(settings: Settings = Depends(get_settings)) -> list[dict[str, str]]:
    items = []
    for path in sorted(settings.upload_dir.glob('*__*')):
        file_id, filename = path.name.split('__', 1)
        items.append({'file_id': file_id, 'filename': filename, 'path': str(path)})
    return items
