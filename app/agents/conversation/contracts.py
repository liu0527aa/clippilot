from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    role: str  # "user" | "assistant"
    content: str
    attached_file_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ChatSession(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid4()))
    messages: list[ChatMessage] = Field(default_factory=list)
    accumulated_file_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str
    uploaded_file_ids: list[str] = Field(default_factory=list)


class ChatEventType(str, Enum):
    intent_detected = "intent_detected"
    thinking = "thinking"
    stage_started = "stage_started"
    stage_completed = "stage_completed"
    chat_message = "chat_message"
    clip_result = "clip_result"
    title_result = "title_result"
    done = "done"
    error = "error"


class ChatEvent(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    session_id: str
    type: ChatEventType
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class InMemorySessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, ChatSession] = {}
        self._lock = asyncio.Lock()

    async def get_or_create(self, session_id: str | None) -> ChatSession:
        async with self._lock:
            if session_id and session_id in self._sessions:
                return self._sessions[session_id]
            session = ChatSession(session_id=session_id or str(uuid4()))
            self._sessions[session.session_id] = session
            return session

    async def append_message(self, session_id: str, msg: ChatMessage) -> None:
        async with self._lock:
            session = self._sessions[session_id]
            session.messages.append(msg)
            for fid in msg.attached_file_ids:
                if fid not in session.accumulated_file_ids:
                    session.accumulated_file_ids.append(fid)
