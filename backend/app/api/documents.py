from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models import Document, User
from app.providers.factory import get_embedding_provider
from app.schemas.documents import DocumentRead, ReindexResponse, UrlImportRequest
from app.services.ingest import delete_document, process_uploaded_document, process_url_document, rebuild_user_index
from app.storage.faiss_store import UserVectorStore

router = APIRouter(prefix='/documents', tags=['documents'])


@router.post('/upload', response_model=DocumentRead)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentRead:
    settings = get_settings()
    embedder = get_embedding_provider()
    vector_store = UserVectorStore(settings.index_dir)
    document = await process_uploaded_document(db, current_user, file, embedder, vector_store, settings)
    return DocumentRead.model_validate(document)


@router.post('/from-url', response_model=DocumentRead)
async def import_from_url(
    payload: UrlImportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentRead:
    settings = get_settings()
    embedder = get_embedding_provider()
    vector_store = UserVectorStore(settings.index_dir)
    document = await process_url_document(
        db=db,
        current_user=current_user,
        url=str(payload.url),
        title=payload.title,
        embedder=embedder,
        vector_store=vector_store,
        settings=settings,
    )
    return DocumentRead.model_validate(document)


@router.get('', response_model=list[DocumentRead])
def list_documents(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> list[DocumentRead]:
    statement = (
        select(Document)
        .where(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
    )
    documents = list(db.scalars(statement).all())
    return [DocumentRead.model_validate(document) for document in documents]


@router.delete('/{document_id}')
def remove_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    document = db.get(Document, document_id)
    if not document or document.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Document not found')

    settings = get_settings()
    embedder = get_embedding_provider()
    vector_store = UserVectorStore(settings.index_dir)
    delete_document(db, document, embedder, vector_store, settings)
    return {'status': 'deleted'}


@router.post('/reindex', response_model=ReindexResponse)
def reindex_documents(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> ReindexResponse:
    settings = get_settings()
    embedder = get_embedding_provider()
    vector_store = UserVectorStore(settings.index_dir)
    indexed_chunks = rebuild_user_index(db, current_user.id, embedder, vector_store)
    return ReindexResponse(indexed_chunks=indexed_chunks, provider=embedder.provider_name, model=embedder.model_name)
