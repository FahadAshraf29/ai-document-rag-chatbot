from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import faiss
import numpy as np


class UserVectorStore:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _index_path(self, user_id: str) -> Path:
        return self.base_dir / f'{user_id}.faiss'

    def _meta_path(self, user_id: str) -> Path:
        return self.base_dir / f'{user_id}.json'

    def save(
        self,
        user_id: str,
        vectors: list[list[float]],
        items: list[dict],
        provider: str,
        model: str,
        dimension: int,
    ) -> None:
        index_path = self._index_path(user_id)
        meta_path = self._meta_path(user_id)

        array = np.array(vectors, dtype='float32')
        if array.ndim != 2:
            raise ValueError('Vectors must be a 2D array')
        faiss.normalize_L2(array)

        index = faiss.IndexFlatIP(dimension)
        index.add(array)
        faiss.write_index(index, str(index_path))

        metadata = {
            'provider': provider,
            'model': model,
            'dimension': dimension,
            'count': len(items),
            'updated_at': datetime.now(timezone.utc).isoformat(),
            'items': items,
        }
        meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')

    def delete(self, user_id: str) -> None:
        for path in (self._index_path(user_id), self._meta_path(user_id)):
            if path.exists():
                path.unlink()

    def load_metadata(self, user_id: str) -> dict | None:
        meta_path = self._meta_path(user_id)
        if not meta_path.exists():
            return None
        return json.loads(meta_path.read_text(encoding='utf-8'))

    def compatible(self, user_id: str, provider: str, model: str, dimension: int | None = None) -> bool:
        metadata = self.load_metadata(user_id)
        if not metadata:
            return False
        if metadata.get('provider') != provider:
            return False
        if metadata.get('model') != model:
            return False
        if dimension is not None and metadata.get('dimension') != dimension:
            return False
        return self._index_path(user_id).exists()

    def search(self, user_id: str, query_vector: list[float], top_k: int) -> list[dict]:
        metadata = self.load_metadata(user_id)
        if not metadata:
            return []
        index_path = self._index_path(user_id)
        if not index_path.exists():
            return []

        index = faiss.read_index(str(index_path))
        if index.ntotal == 0:
            return []

        query = np.array([query_vector], dtype='float32')
        faiss.normalize_L2(query)
        k = min(max(top_k, 1), index.ntotal)
        scores, ids = index.search(query, k)

        results: list[dict] = []
        items = metadata.get('items', [])
        for score, idx in zip(scores[0], ids[0]):
            if idx < 0 or idx >= len(items):
                continue
            result = dict(items[idx])
            result['score'] = float(score)
            results.append(result)
        return results
