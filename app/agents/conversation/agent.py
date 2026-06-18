from __future__ import annotations

import json
import logging
from typing import AsyncGenerator

from app.agents.conversation.contracts import (
    ChatEvent,
    ChatEventType,
    ChatMessage,
    ChatRequest,
    ChatSession,
    InMemorySessionStore,
)
from app.agents.contracts import ClipPilotJobRequest
from app.agents.naming.contracts import NamingRequest
from app.agents.naming.graph import NamingWorkflow
from app.infrastructure.events.event_sink import InMemoryJobEventSink
from app.infrastructure.events.run_manager import JobRunManager
from app.infrastructure.llm.llm_client import LLMAssistant, _detect_intent

logger = logging.getLogger(__name__)

_JOB_EVENT_TO_CHAT: dict[str, ChatEventType] = {
    "job_created": ChatEventType.thinking,
    "stage_started": ChatEventType.stage_started,
    "stage_completed": ChatEventType.stage_completed,
    "insight": ChatEventType.stage_completed,
    "artifact_created": ChatEventType.stage_completed,
    "job_succeeded": ChatEventType.clip_result,
    "job_failed": ChatEventType.error,
}


def _fmt(event: ChatEvent) -> str:
    return f"id: {event.id}\nevent: {event.type.value}\ndata: {event.model_dump_json()}\n\n"


class ConversationAgent:
    def __init__(
        self,
        *,
        session_store: InMemorySessionStore,
        run_manager: JobRunManager,
        naming_workflow: NamingWorkflow,
        event_sink: InMemoryJobEventSink,
        llm: LLMAssistant,
    ) -> None:
        self._store = session_store
        self._run_manager = run_manager
        self._naming = naming_workflow
        self._sink = event_sink
        self._llm = llm

    async def process(self, request: ChatRequest) -> AsyncGenerator[str, None]:
        session = await self._store.get_or_create(request.session_id)
        all_file_ids = list(dict.fromkeys(session.accumulated_file_ids + request.uploaded_file_ids))

        # Persist user message
        user_msg = ChatMessage(
            role="user",
            content=request.message,
            attached_file_ids=request.uploaded_file_ids,
        )
        await self._store.append_message(session.session_id, user_msg)

        intent = _detect_intent(request.message)
        logger.info("Chat session=%s intent=%s", session.session_id, intent)

        yield _fmt(ChatEvent(
            session_id=session.session_id,
            type=ChatEventType.intent_detected,
            message=f"识别意图：{intent}",
            data={"intent": intent, "session_id": session.session_id},
        ))

        if intent == "highlight":
            async for chunk in self._run_clip_workflow(session, request.message, all_file_ids):
                yield chunk
        elif intent == "title":
            async for chunk in self._run_naming_workflow(session, request.message, all_file_ids):
                yield chunk
        else:
            async for chunk in self._run_chat_response(session, request.message, intent, all_file_ids):
                yield chunk

        yield _fmt(ChatEvent(
            session_id=session.session_id,
            type=ChatEventType.done,
            message="完成",
        ))

    async def _run_clip_workflow(
        self, session: ChatSession, message: str, file_ids: list[str]
    ) -> AsyncGenerator[str, None]:
        yield _fmt(ChatEvent(
            session_id=session.session_id,
            type=ChatEventType.thinking,
            message="正在启动视频剪辑流程，请稍候…",
        ))

        job_request = ClipPilotJobRequest(
            prompt=message,
            uploaded_file_ids=file_ids,
            desired_durations=[15, 30],
            desired_clip_count=3,
        )
        job_id = await self._run_manager.start_job(job_request)

        async for job_event in self._sink.subscribe(job_id):
            chat_type = _JOB_EVENT_TO_CHAT.get(job_event.type.value, ChatEventType.stage_completed)
            chat_evt = ChatEvent(
                session_id=session.session_id,
                type=chat_type,
                message=job_event.message,
                data={"job_id": job_id, "stage": job_event.stage, **job_event.data},
            )
            yield _fmt(chat_evt)
            if job_event.type.value in ("job_succeeded", "job_failed"):
                break

    async def _run_naming_workflow(
        self, session: ChatSession, message: str, file_ids: list[str]
    ) -> AsyncGenerator[str, None]:
        yield _fmt(ChatEvent(
            session_id=session.session_id,
            type=ChatEventType.thinking,
            message="正在分析视频内容，生成标题候选…",
        ))
        try:
            naming_req = NamingRequest(prompt=message, uploaded_file_ids=file_ids)
            result = await self._naming.run(request=naming_req)
            yield _fmt(ChatEvent(
                session_id=session.session_id,
                type=ChatEventType.title_result,
                message=f"已生成 {len(result.titles)} 个标题候选",
                data=result.model_dump(mode="json"),
            ))
        except Exception as exc:
            logger.exception("Naming workflow failed")
            yield _fmt(ChatEvent(
                session_id=session.session_id,
                type=ChatEventType.error,
                message=f"标题生成失败：{exc}",
            ))

    async def _run_chat_response(
        self, session: ChatSession, message: str, intent: str, file_ids: list[str]
    ) -> AsyncGenerator[str, None]:
        yield _fmt(ChatEvent(
            session_id=session.session_id,
            type=ChatEventType.thinking,
            message="思考中…",
        ))
        history = [
            {"role": m.role, "content": m.content}
            for m in session.messages[-10:]
        ]
        try:
            response_text = await self._llm.generate_chat_response(
                messages=history,
                intent=intent,
                has_video=bool(file_ids),
            )
        except Exception as exc:
            logger.exception("Chat response failed")
            response_text = f"抱歉，处理您的请求时出现错误：{exc}"

        yield _fmt(ChatEvent(
            session_id=session.session_id,
            type=ChatEventType.chat_message,
            message=response_text,
            data={"content": response_text},
        ))

        # Persist assistant reply
        asst_msg = ChatMessage(role="assistant", content=response_text)
        await self._store.append_message(session.session_id, asst_msg)
