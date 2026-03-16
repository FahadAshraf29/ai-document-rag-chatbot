from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models import ChatMessage, ChatSession, User, utcnow
from app.providers.factory import get_embedding_provider, get_llm_provider
from app.schemas.chat import (
    ChatAnswerResponse,
    ChatMessageRead,
    ChatRequest,
    ChatSessionCreate,
    ChatSessionRead,
)
from app.services.rag import generate_rag_answer
from app.storage.faiss_store import UserVectorStore

router = APIRouter(prefix='/chat', tags=['chat'])


@router.post('/sessions', response_model=ChatSessionRead)
def create_session(
    payload: ChatSessionCreate | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatSessionRead:
    title = (payload.title if payload else None) or 'New chat'
    session = ChatSession(user_id=current_user.id, title=title)
    db.add(session)
    db.commit()
    db.refresh(session)
    return ChatSessionRead.model_validate(session)


@router.get('/sessions', response_model=list[ChatSessionRead])
def list_sessions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> list[ChatSessionRead]:
    statement = (
        select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
    )
    sessions = list(db.scalars(statement).all())
    return [ChatSessionRead.model_validate(session) for session in sessions]


@router.delete('/sessions/{session_id}')
def delete_session(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    session = db.get(ChatSession, session_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Chat session not found')

    db.delete(session)
    db.commit()
    return {'status': 'deleted'}


@router.get('/sessions/{session_id}/messages', response_model=list[ChatMessageRead])
def session_messages(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ChatMessageRead]:
    session = db.get(ChatSession, session_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Chat session not found')

    statement = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
    )
    messages = list(db.scalars(statement).all())
    return [ChatMessageRead.model_validate(message) for message in messages]


@router.post('/sessions/{session_id}/messages', response_model=ChatAnswerResponse)
def send_message(
    session_id: str,
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatAnswerResponse:
    session = db.get(ChatSession, session_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Chat session not found')

    user_message = ChatMessage(session_id=session.id, role='user', content=payload.content)
    db.add(user_message)
    db.commit()

    settings = get_settings()
    llm = get_llm_provider()
    embedder = get_embedding_provider()
    vector_store = UserVectorStore(settings.index_dir)

    try:
        answer, sources = generate_rag_answer(
            db=db,
            current_session=session,
            question=payload.content,
            user_id=current_user.id,
            llm=llm,
            embedder=embedder,
            vector_store=vector_store,
            settings=settings,
            document_ids=payload.document_ids,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f'Chat generation failed: {exc}') from exc

    assistant_message = ChatMessage(
        session_id=session.id,
        role='assistant',
        content=answer,
        sources_json=[source.model_dump() for source in sources],
    )
    db.add(assistant_message)
    session.updated_at = utcnow()
    if session.title == 'New chat':
        session.title = payload.content[:60]
    db.commit()
    db.refresh(assistant_message)
    db.refresh(session)

    return ChatAnswerResponse(
        assistant_message=ChatMessageRead.model_validate(assistant_message),
        sources=sources,
    )
