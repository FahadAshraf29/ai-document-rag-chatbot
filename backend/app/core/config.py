from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    APP_NAME: str = 'AI Document Knowledge Assistant'
    API_V1_PREFIX: str = '/api'
    SECRET_KEY: str = 'change-me'
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7
    DATABASE_URL: str = 'sqlite:///./data/app.db'
    CORS_ORIGINS: str = 'http://localhost:3000,http://127.0.0.1:3000'

    CHUNK_SIZE: int = 800
    CHUNK_OVERLAP: int = 120
    RETRIEVAL_TOP_K: int = 6
    RETRIEVAL_SEARCH_MULTIPLIER: int = 10
    MAX_HISTORY_MESSAGES: int = 6

    LLM_PROVIDER: str = 'ollama'
    EMBEDDING_PROVIDER: str = 'sentence_transformers'

    OLLAMA_BASE_URL: str = 'http://localhost:11434'
    OLLAMA_LLM_MODEL: str = 'llama3.1:8b'
    OLLAMA_EMBED_MODEL: str = 'embeddinggemma'
    OLLAMA_EMBED_DIMENSIONS: int | None = None

    OPENAI_BASE_URL: str = 'https://api.openai.com/v1'
    OPENAI_API_KEY: str | None = None
    OPENAI_LLM_MODEL: str = 'gpt-5-mini'
    OPENAI_EMBED_MODEL: str = 'text-embedding-3-small'
    OPENAI_EMBED_DIMENSIONS: int | None = None

    SENTENCE_TRANSFORMER_MODEL: str = 'all-MiniLM-L6-v2'

    @property
    def backend_dir(self) -> Path:
        return Path(__file__).resolve().parents[2]

    @property
    def project_dir(self) -> Path:
        return self.backend_dir.parent

    @property
    def data_dir(self) -> Path:
        return self.backend_dir / 'data'

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / 'uploads'

    @property
    def index_dir(self) -> Path:
        return self.data_dir / 'indexes'

    @property
    def allowed_file_extensions(self) -> set[str]:
        return {'.pdf', '.docx'}

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(',') if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.index_dir.mkdir(parents=True, exist_ok=True)
    return settings
