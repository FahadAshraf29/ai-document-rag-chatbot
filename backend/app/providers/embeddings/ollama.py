from __future__ import annotations

import httpx

from app.providers.embeddings.base import EmbeddingProvider


class OllamaEmbeddingProvider(EmbeddingProvider):
    def __init__(self, base_url: str, model_name: str, dimensions: int | None = None) -> None:
        self.provider_name = 'ollama'
        self.base_url = base_url.rstrip('/')
        self.model_name = model_name
        self._dimension = dimensions

    @property
    def dimension(self) -> int | None:
        return self._dimension

    def _embed(self, texts: list[str]) -> list[list[float]]:
        payload: dict = {'model': self.model_name, 'input': texts}
        if self._dimension:
            payload['dimensions'] = self._dimension

        with httpx.Client(timeout=120.0) as client:
            response = client.post(f'{self.base_url}/api/embed', json=payload)
            response.raise_for_status()
            data = response.json()

        vectors = data.get('embeddings', [])
        if vectors and self._dimension is None:
            self._dimension = len(vectors[0])
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text])[0]
