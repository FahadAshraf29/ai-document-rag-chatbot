from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SourceSnippet(BaseModel):
    chunk_id: str
    document_id: str
    document_name: str
    chunk_index: int
    page_number: int | None = None
    text: str
    score: float


class ChatSessionCreate(BaseModel):
    title: str | None = Field(default='New chat', max_length=255)


class ChatSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class ChatMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    role: str
    content: str
    sources_json: list[dict] | None = None
    created_at: datetime


class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
    document_ids: list[str] | None = None


class ChatAnswerResponse(BaseModel):
    assistant_message: ChatMessageRead
    sources: list[SourceSnippet]
