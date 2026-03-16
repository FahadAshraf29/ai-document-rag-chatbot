from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.system import ProviderSummary

router = APIRouter(prefix='/system', tags=['system'])


@router.get('/providers', response_model=ProviderSummary)
def providers() -> ProviderSummary:
    settings = get_settings()
    llm_model = settings.OPENAI_LLM_MODEL if settings.LLM_PROVIDER == 'openai' else settings.OLLAMA_LLM_MODEL
    if settings.EMBEDDING_PROVIDER == 'openai':
        embedding_model = settings.OPENAI_EMBED_MODEL
    elif settings.EMBEDDING_PROVIDER == 'ollama':
        embedding_model = settings.OLLAMA_EMBED_MODEL
    else:
        embedding_model = settings.SENTENCE_TRANSFORMER_MODEL
    return ProviderSummary(
        llm_provider=settings.LLM_PROVIDER,
        llm_model=llm_model,
        embedding_provider=settings.EMBEDDING_PROVIDER,
        embedding_model=embedding_model,
    )
