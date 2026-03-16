from __future__ import annotations

from pydantic import BaseModel


class ProviderSummary(BaseModel):
    llm_provider: str
    llm_model: str
    embedding_provider: str
    embedding_model: str
