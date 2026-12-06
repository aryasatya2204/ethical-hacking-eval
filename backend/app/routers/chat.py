import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Conversation, Message, QueryLog, User
from ..schemas import ChatIn, ChatOut, ConversationOut, MessageOut
from ..services.llm import LLMUnavailableError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["chat"])


def _own(db: Session, conv_id: int, user: User) -> Conversation:
    conv = db.get(Conversation, conv_id)
    if not conv or conv.user_id != user.id:
        raise HTTPException(404, "Percakapan tidak ditemukan.")
    return conv


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.id.desc())
    return db.scalars(q).all()


@router.get("/conversations/{conv_id}/messages", response_model=list[MessageOut])
def get_messages(conv_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _own(db, conv_id, user).messages


@router.delete("/conversations/{conv_id}", status_code=204)
def delete_conversation(conv_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.delete(_own(db, conv_id, user))
    db.commit()


@router.post("/chat", response_model=ChatOut)
def chat(body: ChatIn, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rag = request.app.state.rag
    if rag is None:
        raise HTTPException(503, f"Sistem pencarian belum siap: {request.app.state.rag_error or 'memuat model'}")

    question = body.message.strip()
    try:
        result = rag.answer(question)
    except LLMUnavailableError:
        log.warning("LLM tidak tersedia setelah retry/fallback")
        raise HTTPException(503, "Layanan AI sedang sibuk. Silakan coba lagi dalam beberapa saat.")
    except Exception:
        log.exception("RAG gagal")
        raise HTTPException(502, "Gagal menghasilkan jawaban. Coba lagi beberapa saat.")

    # Setiap pertanyaan = percakapan baru
    conv = Conversation(user_id=user.id, title=question[:60])
    db.add(conv)
    db.flush()
    db.add(Message(conversation_id=conv.id, role="user", content=question))
    db.add(Message(conversation_id=conv.id, role="assistant", content=result.answer))
    db.add(QueryLog(user_id=user.id, conversation_id=conv.id, question=question,
                    rewritten_query=None, answer=result.answer, retrieved=result.retrieved))
    db.commit()
    return ChatOut(conversation_id=conv.id, answer=result.answer)