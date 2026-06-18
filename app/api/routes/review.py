from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix='/review', tags=['review'])


@router.get('/health')
async def review_health() -> dict[str, str]:
    return {'status': 'ready', 'feature': 'review placeholders'}
