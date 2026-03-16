from __future__ import annotations

from app.core.config import Settings
from app.providers.embeddings.base import EmbeddingProvider
from app.schemas.chat import SourceSnippet
from app.services.ingest import rebuild_user_index
from app.storage.faiss_store import UserVectorStore
from sqlalchemy.orm import Session


def retrieve_relevant_chunks(
    db: Session,
    user_id: str,
    question: str,
    embedder: EmbeddingProvider,
    vector_store: UserVectorStore,
    settings: Settings,
    document_ids: list[str] | None = None,
) -> list[SourceSnippet]:
    if not vector_store.compatible(user_id, embedder.provider_name, embedder.model_name, embedder.dimension):
        rebuild_user_index(db, user_id, embedder, vector_store)

    metadata = vector_store.load_metadata(user_id)
    if not metadata or not metadata.get('count'):
        return []

    search_k = metadata['count'] if document_ids else min(
        metadata['count'],
        settings.RETRIEVAL_TOP_K * settings.RETRIEVAL_SEARCH_MULTIPLIER,
    )
    query_vector = embedder.embed_query(question)
    raw_results = vector_store.search(user_id, query_vector, search_k)

    filtered: list[dict] = []
    allowed = set(document_ids or [])
    for result in raw_results:
        if allowed and result['document_id'] not in allowed:
            continue
        filtered.append(result)
        if len(filtered) >= settings.RETRIEVAL_TOP_K:
            break

    return [SourceSnippet(**item) for item in filtered]
