"""SQLAlchemy ORM models for PostgreSQL persistence in AccessLearn."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserModel(Base):
    """Represents a university user owning uploaded learning materials."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(128), default="University User")
    email: Mapped[str | None] = mapped_column(String(256), nullable=True)
    role: Mapped[str] = mapped_column(String(32), default="educator")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    sessions: Mapped[list["UserSessionModel"]] = relationship(back_populates="user")
    documents: Mapped[list["DocumentModel"]] = relationship(back_populates="user")
    jobs: Mapped[list["ProcessingJobModel"]] = relationship(back_populates="user")


class UserSessionModel(Base):
    """Represents a local university instructor/student workspace session."""

    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        default="default-university-user",
        index=True,
    )
    session_label: Mapped[str] = mapped_column(String(128), default="Default University Session")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    last_active_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    user: Mapped["UserModel"] = relationship(back_populates="sessions")
    documents: Mapped[list["DocumentModel"]] = relationship(back_populates="session")
    jobs: Mapped[list["ProcessingJobModel"]] = relationship(back_populates="session")


class DocumentModel(Base):
    """Stores uploaded educational material metadata and extracted source content."""

    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        default="default-university-user",
        index=True,
    )
    session_id: Mapped[str] = mapped_column(ForeignKey("user_sessions.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    pages_or_slides: Mapped[int] = mapped_column(Integer, default=0)
    unit_label: Mapped[str] = mapped_column(String(32), default="sections")
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    char_count: Mapped[int] = mapped_column(Integer, default=0)
    image_count: Mapped[int] = mapped_column(Integer, default=0)
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    user: Mapped["UserModel"] = relationship(back_populates="documents")
    session: Mapped["UserSessionModel"] = relationship(back_populates="documents")
    jobs: Mapped[list["ProcessingJobModel"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class ProcessingJobModel(Base):
    """Tracks the seven-agent LangGraph processing lifecycle for an uploaded document."""

    __tablename__ = "processing_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        default="default-university-user",
        index=True,
    )
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("user_sessions.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="uploaded", index=True)
    current_stage: Mapped[str] = mapped_column(String(256), default="Uploaded – ready to process")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    agents_state: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["UserModel"] = relationship(back_populates="jobs")
    session: Mapped["UserSessionModel"] = relationship(back_populates="jobs")
    document: Mapped["DocumentModel"] = relationship(back_populates="jobs")
    logs: Mapped[list["AgentExecutionLogModel"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="AgentExecutionLogModel.id"
    )
    result: Mapped["GeneratedResultModel | None"] = relationship(
        back_populates="job", cascade="all, delete-orphan", uselist=False
    )
    verification: Mapped["VerificationReportModel | None"] = relationship(
        back_populates="job", cascade="all, delete-orphan", uselist=False
    )


class AgentExecutionLogModel(Base):
    """Immutable audit log of individual agent transitions, outputs, and errors."""

    __tablename__ = "agent_execution_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("processing_jobs.id", ondelete="CASCADE"), index=True)
    agent_id: Mapped[str] = mapped_column(String(64), default="supervisor")
    agent_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="info")
    level: Mapped[str] = mapped_column(String(16), default="info")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    job: Mapped["ProcessingJobModel"] = relationship(back_populates="logs")


class GeneratedResultModel(Base):
    """Stores generated accessible learning formats and user-edited revisions."""

    __tablename__ = "generated_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        ForeignKey("processing_jobs.id", ondelete="CASCADE"), unique=True, index=True
    )
    summary: Mapped[str] = mapped_column(Text, default="")
    simplified_notes: Mapped[str] = mapped_column(Text, default="")
    dyslexia_friendly_text: Mapped[str] = mapped_column(Text, default="")
    image_descriptions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    accessibility_recommendations: Mapped[list[str]] = mapped_column(JSON, default=list)
    audio_script: Mapped[str] = mapped_column(Text, default="")
    audio_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    audio_filename: Mapped[str | None] = mapped_column(String(256), nullable=True)
    audio_status: Mapped[str] = mapped_column(String(32), default="not_started")
    audio_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_dir: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    job: Mapped["ProcessingJobModel"] = relationship(back_populates="result")


class VerificationReportModel(Base):
    """Stores Verification Agent completeness audit and human approval status."""

    __tablename__ = "verification_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        ForeignKey("processing_jobs.id", ondelete="CASCADE"), unique=True, index=True
    )
    overall_status: Mapped[str] = mapped_column(String(32), default="incomplete")
    score: Mapped[int] = mapped_column(Integer, default=0)
    checks: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    recommendations: Mapped[list[str]] = mapped_column(JSON, default=list)
    summary: Mapped[str] = mapped_column(Text, default="")
    approval_status: Mapped[str] = mapped_column(String(32), default="pending")
    approved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    job: Mapped["ProcessingJobModel"] = relationship(back_populates="verification")


class ConversationModel(Base):
    """Stores persistent AI Chat conversations scoped per user."""

    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        default="default-university-user",
        index=True,
    )
    title: Mapped[str] = mapped_column(String(256), default="New Study Conversation")
    is_title_custom: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, index=True
    )

    messages: Mapped[list["ChatMessageModel"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="ChatMessageModel.id"
    )
    attachments: Mapped[list["ConversationAttachmentModel"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="ConversationAttachmentModel.id"
    )


class ChatMessageModel(Base):
    """Stores individual user and assistant chat messages (without duplicating full document text)."""

    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(String(24), default="text")
    attachment_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    audio_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    conversation: Mapped["ConversationModel"] = relationship(back_populates="messages")


class ConversationAttachmentModel(Base):
    """Stores uploaded PDF/PPTX/DOCX context attached to a chat conversation."""

    __tablename__ = "conversation_attachments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        default="default-university-user",
        index=True,
    )
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    pages_or_slides: Mapped[int] = mapped_column(Integer, default=0)
    unit_label: Mapped[str] = mapped_column(String(32), default="sections")
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    conversation: Mapped["ConversationModel"] = relationship(back_populates="attachments")
