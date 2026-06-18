from __future__ import annotations

from fastapi import APIRouter, Depends

from app.agents.naming.contracts import NamingRequest, NamingResult
from app.agents.naming.graph import NamingWorkflow
from app.api.deps import get_naming_workflow

router = APIRouter(prefix='/naming', tags=['naming'])


@router.post('', response_model=NamingResult)
async def suggest_video_titles(
    request: NamingRequest,
    workflow: NamingWorkflow = Depends(get_naming_workflow),
) -> NamingResult:
    return await workflow.run(request=request)
