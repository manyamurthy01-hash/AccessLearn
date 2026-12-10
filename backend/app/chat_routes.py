
"""Persistent AI Chat API for AccessLearn."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from sqlalchemy import select

from .config import CHAT_UPLOADS_DIR
from .database import get_db_session
from .db_models import ChatMessageModel, ConversationModel
from .services.gemini_service import generate_text_with_gemini, generate_image_chat_with_gemini
from .storage import DEFAULT_USER_ID, _ensure_user_and_session


router = APIRouter(prefix="/api/chat", tags=["AI Chat"])


class MessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=12000)


class RenameRequest(BaseModel):
    title: str = Field(min_length=1, max_length=256)


def _conversation_dict(conversation):
    return {
        "id": conversation.id,
        "title": conversation.title,
        "is_title_custom": conversation.is_title_custom,
        "created_at": conversation.created_at.isoformat(),
        "updated_at": conversation.updated_at.isoformat(),
    }


def _message_dict(message):
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "mode": message.mode,
        "created_at": message.created_at.isoformat(),
    }


def _get_conversation(session, conversation_id):
    conversation = session.scalar(
        select(ConversationModel).where(
            ConversationModel.id == conversation_id,
            ConversationModel.user_id == DEFAULT_USER_ID,
        )
    )
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@router.get("/conversations")
def list_conversations():
    with get_db_session() as session:
        _ensure_user_and_session(session)
        conversations = session.scalars(
            select(ConversationModel)
            .where(ConversationModel.user_id == DEFAULT_USER_ID)
            .order_by(ConversationModel.updated_at.desc())
        ).all()

        return {"conversations": [_conversation_dict(c) for c in conversations]}


@router.post("/conversations")
def create_conversation():
    with get_db_session() as session:
        _ensure_user_and_session(session)
        conversation = ConversationModel(
            id=uuid.uuid4().hex,
            user_id=DEFAULT_USER_ID,
            title="New Study Conversation",
        )
        session.add(conversation)
        session.flush()
        return _conversation_dict(conversation)


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str):
    with get_db_session() as session:
        conversation = _get_conversation(session, conversation_id)
        messages = session.scalars(
            select(ChatMessageModel)
            .where(ChatMessageModel.conversation_id == conversation_id)
            .order_by(ChatMessageModel.id.asc())
        ).all()

        return {
            "conversation": _conversation_dict(conversation),
            "messages": [_message_dict(m) for m in messages],
        }


@router.post("/conversations/{conversation_id}/messages")
def send_message(conversation_id: str, request: MessageRequest):
    user_text = request.content.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    with get_db_session() as session:
        _ensure_user_and_session(session)
        conversation = _get_conversation(session, conversation_id)

        history = session.scalars(
            select(ChatMessageModel)
            .where(ChatMessageModel.conversation_id == conversation_id)
            .order_by(ChatMessageModel.id.desc())
            .limit(12)
        ).all()
        history.reverse()

        user_message = ChatMessageModel(
            conversation_id=conversation_id,
            role="user",
            content=user_text,
            mode="text",
        )
        session.add(user_message)
        session.flush()

        prompt_history = "\n".join(
            f"{m.role}: {m.content[:3000]}" for m in history
        )
        prompt = (
            f"Conversation so far:\n{prompt_history}\n\n"
            f"User: {user_text}\n\n"
            "Respond helpfully and clearly. You are AccessLearn, an AI learning "
            "assistant. Explain academic topics in accessible language. "
            "Use headings or examples when useful."
        )

        try:
            answer = generate_text_with_gemini(
                "You are AccessLearn, a friendly and accurate university learning assistant.",
                prompt,
            )
        except Exception as exc:
            session.delete(user_message)
            raise HTTPException(
                status_code=502,
                detail=f"AI response could not be generated: {str(exc)[:300]}",
            ) from exc

        assistant_message = ChatMessageModel(
            conversation_id=conversation_id,
            role="assistant",
            content=answer,
            mode="text",
        )
        session.add(assistant_message)

        if not conversation.is_title_custom and not history:
            conversation.title = user_text[:60]
        conversation.updated_at = datetime.now(timezone.utc)

        session.flush()

        return {
            "user_message": _message_dict(user_message),
            "assistant_message": _message_dict(assistant_message),
            "conversation": _conversation_dict(conversation),
        }


@router.patch("/conversations/{conversation_id}")
def rename_conversation(conversation_id: str, request: RenameRequest):
    title = request.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Title cannot be empty.")

    with get_db_session() as session:
        conversation = _get_conversation(session, conversation_id)
        conversation.title = title
        conversation.is_title_custom = True
        conversation.updated_at = datetime.now(timezone.utc)
        session.flush()
        return _conversation_dict(conversation)


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: str):
    with get_db_session() as session:
        conversation = _get_conversation(session, conversation_id)
        session.delete(conversation)
        return {"success": True, "message": "Conversation deleted."}


@router.post("/conversations/{conversation_id}/image")
async def send_image_message(
    conversation_id: str,
    image: UploadFile = File(...),
    content: str = Form(""),
):
    allowed_types = {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/webp": ".webp",
    }

    mime_type = (image.content_type or "").lower()
    if mime_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Please upload a PNG, JPG, or WebP image.",
        )

    image_bytes = await image.read(8 * 1024 * 1024 + 1)
    if len(image_bytes) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image must be 8 MB or smaller.")

    question = content.strip() or "Please describe this image."
    original_name = (image.filename or "image").replace("\\", "/").split("/")[-1]
    saved_name = f"{uuid.uuid4().hex}{allowed_types[mime_type]}"
    saved_path = CHAT_UPLOADS_DIR / saved_name
    saved_path.write_bytes(image_bytes)

    user_content = f"[Image attached: {original_name}]\n{question}"

    with get_db_session() as session:
        _ensure_user_and_session(session)
        conversation = _get_conversation(session, conversation_id)

        history = session.scalars(
            select(ChatMessageModel)
            .where(ChatMessageModel.conversation_id == conversation_id)
            .order_by(ChatMessageModel.id.desc())
            .limit(12)
        ).all()
        history.reverse()

        user_message = ChatMessageModel(
            conversation_id=conversation_id,
            role="user",
            content=user_content,
            mode="image",
        )
        session.add(user_message)
        session.flush()

        try:
            answer = generate_image_chat_with_gemini(
                image_bytes,
                mime_type,
                "You are AccessLearn, a friendly and accurate university learning assistant. "
                "Analyze the uploaded image and answer the user's question clearly. "
                "Use accessible language.",
                question,
            )
        except Exception as exc:
            session.delete(user_message)
            saved_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=502,
                detail=f"Image response could not be generated: {str(exc)[:300]}",
            ) from exc

        assistant_message = ChatMessageModel(
            conversation_id=conversation_id,
            role="assistant",
            content=answer,
            mode="image",
        )
        session.add(assistant_message)

        if not conversation.is_title_custom and not history:
            conversation.title = question[:60]
        conversation.updated_at = datetime.now(timezone.utc)

        session.flush()

        return {
            "user_message": _message_dict(user_message),
            "assistant_message": _message_dict(assistant_message),
            "conversation": _conversation_dict(conversation),
        }
