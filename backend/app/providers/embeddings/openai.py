from __future__ import annotations

import httpx

from app.providers.embeddings.base import EmbeddingProvider


class OpenAIEmbeddingProvider(EmbeddingProvider):
    def __init__(self, base_url: str, api_key: str, model_name: str, dimensions: int | None = None) -> None:
        self.provider_name = 'openai'
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.model_name = model_name
        self._dimension = dimensions

    @property
    def dimension(self) -> int | None:
        return self._dimension

    def _embed(self, texts: list[str]) -> list[list[float]]:
        payload: dict = {
            'model': self.model_name,
            'input': texts,
            'encoding_format': 'float',
        }
        if self._dimension:
            payload['dimensions'] = self._dimension

        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
        }

        with httpx.Client(timeout=120.0) as client:
            response = client.post(f'{self.base_url}/embeddings', headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()

        vectors = [item['embedding'] for item in data.get('data', [])]
        if vectors and self._dimension is None:
            self._dimension = len(vectors[0])
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text])[0]
