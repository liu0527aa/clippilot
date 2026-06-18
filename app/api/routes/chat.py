from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.agents.conversation.agent import ConversationAgent
from app.agents.conversation.contracts import ChatRequest
from app.api.deps import get_conversation_agent

router = APIRouter(prefix='/chat', tags=['chat'])


@router.post('')
async def chat(
    request: ChatRequest,
    agent: ConversationAgent = Depends(get_conversation_agent),
) -> StreamingResponse:
    async def generate():
        async for chunk in agent.process(request):
            yield chunk

    return StreamingResponse(generate(), media_type='text/event-stream')
