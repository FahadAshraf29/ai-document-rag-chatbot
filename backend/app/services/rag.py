from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import ChatMessage, ChatSession
from app.providers.embeddings.base import EmbeddingProvider
from app.providers.llm.base import LLMProvider
from app.schemas.chat import SourceSnippet
from app.services.retriever import retrieve_relevant_chunks
from app.storage.faiss_store import UserVectorStore

SYSTEM_PROMPT = """
You are a document QA assistant.

Answer the user's question using ONLY the retrieved document context and relevant prior chat history.

Rules:
- Do NOT repeat the user's question.
- Do NOT say phrases like "according to the retrieved context".
- Do NOT dump raw URLs or repeat URLs.
- Keep the answer short, direct, and practical.
- Cite supporting sources with [1], [2], etc. when useful.
- If the answer is not found, say: "I couldn't find this information in the uploaded documents."
""".strip()


def _build_context(sources: list[SourceSnippet]) -> str:
    parts: list[str] = []
    for idx, source in enumerate(sources, start=1):
        page = f" | page {source.page_number}" if source.page_number else ""
        parts.append(f"[{idx}] {source.document_name}{page}\n{source.text}")
    return "\n\n".join(parts)


def _history_messages(db: Session, session_id: str, settings: Settings) -> list[dict[str, str]]:
    statement = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(settings.MAX_HISTORY_MESSAGES)
    )
    messages = list(db.scalars(statement).all())
    messages.reverse()
    return [{"role": message.role, "content": message.content} for message in messages]


def _dedupe_lines(text: str) -> str:
    seen: set[str] = set()
    cleaned: list[str] = []

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        key = stripped.lower()
        if key in seen:
            continue

        seen.add(key)
        cleaned.append(stripped)

    return "\n".join(cleaned)


def _clean_answer(text: str) -> str:
    cleaned = text.strip()

    # Remove repeated raw URLs
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    cleaned = re.sub(r"www\.\S+", "", cleaned)

    # Remove common prompt-y phrases
    cleaned = re.sub(
        r"(?i)^according to the retrieved context,?\s*",
        "",
        cleaned,
    )
    cleaned = re.sub(
        r'(?i)^the answer to the question\s*"[^"]+"\s*is:?\s*',
        "",
        cleaned,
    )
    cleaned = re.sub(
        r"(?i)^based on the provided context,?\s*",
        "",
        cleaned,
    )

    cleaned = _dedupe_lines(cleaned)
    cleaned = cleaned.strip()

    return cleaned


def _dedupe_sources(sources: list[SourceSnippet]) -> list[SourceSnippet]:
    """
    Deduplicate sources for display/context building.

    Keeps the highest-scoring occurrence for each unique (document_name, page_number) pair.
    If page_number is None, all chunks from the same document collapse into one source entry.
    """
    best_by_key: dict[tuple[str, int | None], SourceSnippet] = {}

    for source in sources:
        key = (source.document_name.strip().lower(), source.page_number)
        existing = best_by_key.get(key)

        if existing is None or source.score > existing.score:
            best_by_key[key] = source

    unique_sources = list(best_by_key.values())
    unique_sources.sort(key=lambda item: item.score, reverse=True)
    return unique_sources


def generate_rag_answer(
    db: Session,
    current_session: ChatSession,
    question: str,
    user_id: str,
    llm: LLMProvider,
    embedder: EmbeddingProvider,
    vector_store: UserVectorStore,
    settings: Settings,
    document_ids: list[str] | None = None,
) -> tuple[str, list[SourceSnippet]]:
    sources = retrieve_relevant_chunks(
        db=db,
        user_id=user_id,
        question=question,
        embedder=embedder,
        vector_store=vector_store,
        settings=settings,
        document_ids=document_ids,
    )

    if not sources:
        return "I couldn't find this information in the uploaded documents.", []

    # Deduplicate repeated chunks from the same source before building final prompt
    sources = _dedupe_sources(sources)

    context = _build_context(sources)
    history = _history_messages(db, current_session.id, settings)

    prompt = (
        "Answer the user's question using only the context below.\n\n"
        f"Question:\n{question}\n\n"
        f"Context:\n{context}\n\n"
        "Write a clean answer in plain language. Use citations like [1] when relevant."
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *history,
        {"role": "user", "content": prompt},
    ]

    result = llm.generate(messages, temperature=0.1, max_output_tokens=800)
    answer = result.text.strip() or "I couldn't generate an answer from the retrieved context."
    answer = _clean_answer(answer)

    if not answer:
        answer = "I couldn't generate an answer from the retrieved context."

    return answer, sources