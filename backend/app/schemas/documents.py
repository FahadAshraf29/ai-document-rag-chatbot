from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    content_type: str | None
    status: str
    error_message: str | None
    page_count: int | None
    chunk_count: int
    created_at: datetime
    updated_at: datetime


class ReindexResponse(BaseModel):
    indexed_chunks: int
    provider: str
    model: str


class UrlImportRequest(BaseModel):
    url: HttpUrl
    title: str | None = Field(default=None, max_length=255)
