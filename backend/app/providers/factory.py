from __future__ import annotations

from functools import lru_cache

from app.core.config import get_settings
from app.providers.embeddings.base import EmbeddingProvider
from app.providers.embeddings.ollama import OllamaEmbeddingProvider
from app.providers.embeddings.openai import OpenAIEmbeddingProvider
from app.providers.embeddings.sentence_transformers_provider import SentenceTransformerEmbeddingProvider
from app.providers.llm.base import LLMProvider
from app.providers.llm.ollama import OllamaLLMProvider
from app.providers.llm.openai import OpenAILLMProvider


@lru_cache
def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    provider = settings.LLM_PROVIDER.lower().strip()
    if provider == 'ollama':
        return OllamaLLMProvider(settings.OLLAMA_BASE_URL, settings.OLLAMA_LLM_MODEL)
    if provider == 'openai':
        if not settings.OPENAI_API_KEY:
            raise ValueError('OPENAI_API_KEY is required when LLM_PROVIDER=openai')
        return OpenAILLMProvider(settings.OPENAI_BASE_URL, settings.OPENAI_API_KEY, settings.OPENAI_LLM_MODEL)
    raise ValueError(f'Unsupported LLM provider: {settings.LLM_PROVIDER}')


@lru_cache
def get_embedding_provider() -> EmbeddingProvider:
    settings = get_settings()
    provider = settings.EMBEDDING_PROVIDER.lower().strip()
    if provider == 'sentence_transformers':
        return SentenceTransformerEmbeddingProvider(settings.SENTENCE_TRANSFORMER_MODEL)
    if provider == 'ollama':
        return OllamaEmbeddingProvider(
            settings.OLLAMA_BASE_URL,
            settings.OLLAMA_EMBED_MODEL,
            settings.OLLAMA_EMBED_DIMENSIONS,
        )
    if provider == 'openai':
        if not settings.OPENAI_API_KEY:
            raise ValueError('OPENAI_API_KEY is required when EMBEDDING_PROVIDER=openai')
        return OpenAIEmbeddingProvider(
            settings.OPENAI_BASE_URL,
            settings.OPENAI_API_KEY,
            settings.OPENAI_EMBED_MODEL,
            settings.OPENAI_EMBED_DIMENSIONS,
        )
    raise ValueError(f'Unsupported embedding provider: {settings.EMBEDDING_PROVIDER}')
