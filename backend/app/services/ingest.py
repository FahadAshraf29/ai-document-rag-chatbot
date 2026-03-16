from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import httpx
from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.models import Document, DocumentChunk, User
from app.providers.embeddings.base import EmbeddingProvider
from app.services.chunker import chunk_sections
from app.services.parser import parse_document
from app.storage.faiss_store import UserVectorStore

MAX_REMOTE_FILE_BYTES = 5 * 1024 * 1024  # 5 MB


async def process_uploaded_document(
    db: Session,
    current_user: User,
    upload_file: UploadFile,
    embedder: EmbeddingProvider,
    vector_store: UserVectorStore,
    settings: Settings,
) -> Document:
    filename = upload_file.filename or 'document'
    suffix = Path(filename).suffix.lower()

    if suffix not in settings.allowed_file_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Only PDF and DOCX files are supported',
        )

    stored_filename = f'{uuid4()}{suffix}'
    user_upload_dir = settings.upload_dir / current_user.id
    user_upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = user_upload_dir / stored_filename

    file_bytes = await upload_file.read()
    file_path.write_bytes(file_bytes)

    document = Document(
        user_id=current_user.id,
        stored_filename=stored_filename,
        original_filename=filename,
        content_type=upload_file.content_type,
        status='processing',
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    return _process_document_from_file(
        db=db,
        document=document,
        file_path=file_path,
        user_id=current_user.id,
        embedder=embedder,
        vector_store=vector_store,
        settings=settings,
    )


async def process_url_document(
    db: Session,
    current_user: User,
    url: str,
    title: str | None,
    embedder: EmbeddingProvider,
    vector_store: UserVectorStore,
    settings: Settings,
) -> Document:
    user_upload_dir = settings.upload_dir / current_user.id
    user_upload_dir.mkdir(parents=True, exist_ok=True)

    try:
        timeout = httpx.Timeout(connect=10.0, read=20.0, write=20.0, pool=20.0)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            response = await client.get(
                url,
                headers={
                    'User-Agent': f'{settings.APP_NAME} URL Importer',
                    'Accept': 'text/html,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document;q=0.9,*/*;q=0.8',
                },
            )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=400, detail=f'Failed to fetch URL: {exc}') from exc

    content_type = (response.headers.get('content-type') or '').split(';', 1)[0].strip().lower()
    suffix = _suffix_for_remote_resource(url, content_type)

    if suffix not in {'.pdf', '.docx', '.html'}:
        raise HTTPException(
            status_code=400,
            detail='Only web pages, PDF URLs, and DOCX URLs are supported',
        )

    content_length = len(response.content)
    if content_length > MAX_REMOTE_FILE_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f'Remote file is too large ({content_length} bytes). Maximum allowed is {MAX_REMOTE_FILE_BYTES} bytes.',
        )

    stored_filename = f'{uuid4()}{suffix}'
    file_path = user_upload_dir / stored_filename
    file_path.write_bytes(response.content)

    display_name = (title or _display_name_from_url(url)).strip()
    document = Document(
        user_id=current_user.id,
        stored_filename=stored_filename,
        original_filename=display_name,
        content_type=content_type or None,
        status='processing',
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    return _process_document_from_file(
        db=db,
        document=document,
        file_path=file_path,
        user_id=current_user.id,
        embedder=embedder,
        vector_store=vector_store,
        settings=settings,
    )


def delete_document(
    db: Session,
    document: Document,
    embedder: EmbeddingProvider,
    vector_store: UserVectorStore,
    settings: Settings,
) -> None:
    file_path = settings.upload_dir / document.user_id / document.stored_filename
    db.delete(document)
    db.commit()

    if file_path.exists():
        file_path.unlink()

    rebuild_user_index(db, document.user_id, embedder, vector_store)


def _process_document_from_file(
    db: Session,
    document: Document,
    file_path: Path,
    user_id: str,
    embedder: EmbeddingProvider,
    vector_store: UserVectorStore,
    settings: Settings,
) -> Document:
    try:
        sections = parse_document(file_path)
        if not sections:
            raise ValueError('No extractable text found in the document')

        chunks = chunk_sections(sections, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)
        if not chunks:
            raise ValueError('The document did not produce any text chunks')

        for chunk in chunks:
            db.add(
                DocumentChunk(
                    document_id=document.id,
                    user_id=user_id,
                    chunk_index=chunk.chunk_index,
                    page_number=chunk.page_number,
                    text=chunk.text,
                )
            )

        document.status = 'ready'
        document.page_count = len([section for section in sections if section.page_number is not None]) or None
        document.chunk_count = len(chunks)
        document.error_message = None

        db.commit()
        db.refresh(document)

        rebuild_user_index(db, user_id, embedder, vector_store)
        return document

    except Exception as exc:
        document.status = 'failed'
        document.error_message = str(exc)
        db.commit()
        raise HTTPException(status_code=500, detail=f'Document processing failed: {exc}') from exc


def rebuild_user_index(
    db: Session,
    user_id: str,
    embedder: EmbeddingProvider,
    vector_store: UserVectorStore,
) -> int:
    statement = (
        select(DocumentChunk)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(DocumentChunk.user_id == user_id, Document.status == 'ready')
        .options(joinedload(DocumentChunk.document))
        .order_by(DocumentChunk.created_at.asc())
    )
    chunks = list(db.scalars(statement).all())

    if not chunks:
        vector_store.delete(user_id)
        return 0

    texts = [chunk.text for chunk in chunks]
    vectors = embedder.embed_documents(texts)

    if not vectors:
        vector_store.delete(user_id)
        return 0

    items = [
        {
            'chunk_id': chunk.id,
            'document_id': chunk.document_id,
            'document_name': chunk.document.original_filename,
            'chunk_index': chunk.chunk_index,
            'page_number': chunk.page_number,
            'text': chunk.text,
        }
        for chunk in chunks
    ]

    dimension = len(vectors[0])
    vector_store.save(
    user_id,
    vectors,
    items,
    embedder.provider_name,
    embedder.model_name,
    dimension,
)
    return len(chunks)


def _suffix_for_remote_resource(url: str, content_type: str) -> str:
    lowered = content_type.lower()

    if 'application/pdf' in lowered:
        return '.pdf'
    if 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' in lowered:
        return '.docx'
    if 'text/html' in lowered or 'application/xhtml+xml' in lowered:
        return '.html'

    path = urlparse(url).path.lower()
    if path.endswith('.pdf'):
        return '.pdf'
    if path.endswith('.docx'):
        return '.docx'
    return '.html'


def _display_name_from_url(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc or 'url-document'
    path = parsed.path.strip('/')

    if not path:
        return host

    shortened = path[:80].rstrip('/')
    return f'{host}/{shortened}'