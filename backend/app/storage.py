"""PostgreSQL-backed persistence for AccessLearn documents, jobs, logs, results, and verification."""

import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .config import AUDIO_DIR, IMAGES_DIR, OUTPUTS_DIR, UPLOADS_DIR
from .database import get_db_session
from .db_models import (
    AgentExecutionLogModel,
    DocumentModel,
    GeneratedResultModel,
    ProcessingJobModel,
    UserModel,
    UserSessionModel,
    VerificationReportModel,
)
from .models import (
    AgentState,
    ConversionResults,
    DocumentStats,
    ImageDescriptionItem,
    JobRecord,
    LogEntry,
    VerificationCheck,
    VerificationReport,
    build_initial_agents,
)


DEFAULT_USER_ID = "default-university-user"
DEFAULT_SESSION_ID = "default-university-session"


def _parse_iso(value: Optional[str]) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return datetime.now(timezone.utc)


def _to_iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def _ensure_user_and_session(
    session,
    user_id: str = DEFAULT_USER_ID,
    session_id: str = DEFAULT_SESSION_ID,
) -> tuple[UserModel, UserSessionModel]:
    user = session.get(UserModel, user_id)
    if not user:
        user = UserModel(
            id=user_id,
            display_name="University Educator",
            role="educator",
        )
        session.add(user)
        session.flush()

    user_session = session.get(UserSessionModel, session_id)
    if not user_session:
        user_session = UserSessionModel(
            id=session_id,
            user_id=user_id,
            session_label="Default University Session",
        )
        session.add(user_session)
        session.flush()
    else:
        user_session.last_active_at = datetime.now(timezone.utc)
    return user, user_session


def _orm_to_job_record(orm_job: ProcessingJobModel) -> JobRecord:
    doc = orm_job.document
    res = orm_job.result
    ver = orm_job.verification

    agents = (
        [AgentState.model_validate(item) for item in orm_job.agents_state]
        if orm_job.agents_state
        else build_initial_agents()
    )

    image_items = (
        [ImageDescriptionItem.model_validate(item) for item in (res.image_descriptions or [])]
        if res
        else []
    )

    verification_report = None
    if ver:
        verification_report = VerificationReport(
            overall_status=ver.overall_status,  # type: ignore[arg-type]
            score=ver.score,
            checks=[VerificationCheck.model_validate(c) for c in (ver.checks or [])],
            recommendations=list(ver.recommendations or []),
            summary=ver.summary or "",
            approval_status=ver.approval_status,  # type: ignore[arg-type]
            approved_by=ver.approved_by,
            approved_at=_to_iso(ver.approved_at),
        )

    results = ConversionResults(
        extracted_text=doc.extracted_text if doc else "",
        summary=res.summary if res else "",
        simplified_notes=res.simplified_notes if res else "",
        dyslexia_friendly_text=res.dyslexia_friendly_text if res else "",
        image_descriptions=image_items,
        accessibility_recommendations=list(res.accessibility_recommendations or []) if res else [],
        audio_script=res.audio_script if res else "",
        audio_url=res.audio_url if res else None,
        audio_filename=res.audio_filename if res else None,
        audio_status=res.audio_status if res else "not_started",  # type: ignore[arg-type]
        audio_error=res.audio_error if res else None,
        output_dir=res.output_dir if res else None,
        verification=verification_report,
        edited_at=_to_iso(res.edited_at) if res else None,
    )

    logs = [
        LogEntry(
            timestamp=_to_iso(log.created_at) or "",
            agent=log.agent_name,
            level=log.level if log.level in ("info", "warning", "error") else "info",  # type: ignore[arg-type]
            message=log.message,
        )
        for log in (orm_job.logs or [])
    ]

    return JobRecord(
        id=orm_job.id,
        user_id=orm_job.user_id,
        filename=doc.filename if doc else "",
        file_type=doc.file_type if doc else "",
        file_size_bytes=doc.file_size_bytes if doc else 0,
        uploaded_at=_to_iso(doc.uploaded_at if doc else orm_job.created_at) or "",
        status=orm_job.status,  # type: ignore[arg-type]
        current_stage=orm_job.current_stage,
        error=orm_job.error,
        document_stats=DocumentStats(
            pages_or_slides=doc.pages_or_slides if doc else 0,
            unit_label=doc.unit_label if doc else "sections",
            word_count=doc.word_count if doc else 0,
            char_count=doc.char_count if doc else 0,
            image_count=doc.image_count if doc else 0,
        ),
        agents=agents,
        results=results,
        logs=logs,
    )


def save_job(job: JobRecord, storage_path: Optional[str] = None) -> JobRecord:
    """Create or update a job and its related document, result, and verification rows in PostgreSQL."""
    with get_db_session() as db:
        user_id = job.user_id or DEFAULT_USER_ID
        _ensure_user_and_session(db, user_id=user_id)

        orm_job = db.execute(
            select(ProcessingJobModel)
            .options(
                selectinload(ProcessingJobModel.document),
                selectinload(ProcessingJobModel.result),
                selectinload(ProcessingJobModel.verification),
                selectinload(ProcessingJobModel.logs),
            )
            .where(ProcessingJobModel.id == job.id)
        ).scalar_one_or_none()

        if orm_job is None:
            resolved_path = storage_path or str(find_upload_path(job.id) or (UPLOADS_DIR / job.filename))
            orm_doc = DocumentModel(
                id=job.id,
                user_id=user_id,
                session_id=DEFAULT_SESSION_ID,
                filename=job.filename,
                file_type=job.file_type,
                file_size_bytes=job.file_size_bytes,
                storage_path=resolved_path,
                pages_or_slides=job.document_stats.pages_or_slides,
                unit_label=job.document_stats.unit_label,
                word_count=job.document_stats.word_count,
                char_count=job.document_stats.char_count,
                image_count=job.document_stats.image_count,
                extracted_text=job.results.extracted_text,
                uploaded_at=_parse_iso(job.uploaded_at),
            )
            db.add(orm_doc)
            db.flush()

            orm_job = ProcessingJobModel(
                id=job.id,
                user_id=user_id,
                document_id=orm_doc.id,
                session_id=DEFAULT_SESSION_ID,
                status=job.status,
                current_stage=job.current_stage,
                error=job.error,
                agents_state=[a.model_dump() for a in job.agents],
            )
            db.add(orm_job)
            db.flush()

            orm_res = GeneratedResultModel(
                job_id=job.id,
                summary=job.results.summary,
                simplified_notes=job.results.simplified_notes,
                dyslexia_friendly_text=job.results.dyslexia_friendly_text,
                image_descriptions=[img.model_dump() for img in job.results.image_descriptions],
                accessibility_recommendations=list(job.results.accessibility_recommendations),
                audio_script=job.results.audio_script,
                audio_url=job.results.audio_url,
                audio_filename=job.results.audio_filename,
                audio_status=job.results.audio_status,
                audio_error=job.results.audio_error,
                output_dir=job.results.output_dir,
                edited_at=_parse_iso(job.results.edited_at) if job.results.edited_at else None,
            )
            db.add(orm_res)
        else:
            orm_doc = orm_job.document
            orm_doc.pages_or_slides = job.document_stats.pages_or_slides
            orm_doc.unit_label = job.document_stats.unit_label
            orm_doc.word_count = job.document_stats.word_count
            orm_doc.char_count = job.document_stats.char_count
            orm_doc.image_count = job.document_stats.image_count
            orm_doc.extracted_text = job.results.extracted_text

            orm_job.status = job.status
            orm_job.current_stage = job.current_stage
            orm_job.error = job.error
            orm_job.agents_state = [a.model_dump() for a in job.agents]
            if job.status in ("completed", "failed"):
                orm_job.completed_at = datetime.now(timezone.utc)

            orm_res = orm_job.result
            if orm_res is None:
                orm_res = GeneratedResultModel(job_id=job.id)
                db.add(orm_res)
            orm_res.summary = job.results.summary
            orm_res.simplified_notes = job.results.simplified_notes
            orm_res.dyslexia_friendly_text = job.results.dyslexia_friendly_text
            orm_res.image_descriptions = [img.model_dump() for img in job.results.image_descriptions]
            orm_res.accessibility_recommendations = list(job.results.accessibility_recommendations)
            orm_res.audio_script = job.results.audio_script
            orm_res.audio_url = job.results.audio_url
            orm_res.audio_filename = job.results.audio_filename
            orm_res.audio_status = job.results.audio_status
            orm_res.audio_error = job.results.audio_error
            orm_res.output_dir = job.results.output_dir
            orm_res.edited_at = _parse_iso(job.results.edited_at) if job.results.edited_at else None

        if job.results.verification is not None:
            ver_in = job.results.verification
            orm_ver = orm_job.verification
            if orm_ver is None:
                orm_ver = VerificationReportModel(job_id=job.id)
                db.add(orm_ver)
            orm_ver.overall_status = ver_in.overall_status
            orm_ver.score = ver_in.score
            orm_ver.checks = [c.model_dump() for c in ver_in.checks]
            orm_ver.recommendations = list(ver_in.recommendations)
            orm_ver.summary = ver_in.summary
            orm_ver.approval_status = ver_in.approval_status
            orm_ver.approved_by = ver_in.approved_by
            orm_ver.approved_at = _parse_iso(ver_in.approved_at) if ver_in.approved_at else None

        db.flush()
        db.refresh(orm_job)
        return _orm_to_job_record(orm_job)


def append_agent_log(
    job_id: str,
    agent_id: str,
    agent_name: str,
    status: str,
    message: str,
    level: str = "info",
    error: Optional[str] = None,
    duration_ms: Optional[int] = None,
) -> None:
    """Append a single execution log row into PostgreSQL agent_execution_logs."""
    with get_db_session() as db:
        db.add(
            AgentExecutionLogModel(
                job_id=job_id,
                agent_id=agent_id,
                agent_name=agent_name,
                status=status,
                level=level if level in ("info", "warning", "error") else "info",
                message=message,
                error=error,
                duration_ms=duration_ms,
            )
        )


def update_verification_approval(
    job_id: str,
    approval_status: str,
    approved_by: Optional[str] = None,
) -> Optional[JobRecord]:
    """Update reviewer approval status on a job's verification report."""
    with get_db_session() as db:
        orm_job = db.execute(
            select(ProcessingJobModel)
            .options(
                selectinload(ProcessingJobModel.document),
                selectinload(ProcessingJobModel.result),
                selectinload(ProcessingJobModel.verification),
                selectinload(ProcessingJobModel.logs),
            )
            .where(ProcessingJobModel.id == job_id)
        ).scalar_one_or_none()
        if not orm_job:
            return None

        orm_ver = orm_job.verification
        if orm_ver is None:
            orm_ver = VerificationReportModel(
                job_id=job_id,
                overall_status="incomplete",
                score=0,
                checks=[],
                recommendations=[],
                summary="Manual review recorded before automated verification.",
            )
            db.add(orm_ver)

        orm_ver.approval_status = approval_status
        orm_ver.approved_by = approved_by or "University Reviewer"
        orm_ver.approved_at = datetime.now(timezone.utc) if approval_status != "pending" else None
        db.flush()
        db.refresh(orm_job)
        return _orm_to_job_record(orm_job)


def get_job(job_id: str) -> Optional[JobRecord]:
    """Load a single JobRecord from PostgreSQL by ID, or return None if missing."""
    with get_db_session() as db:
        orm_job = db.execute(
            select(ProcessingJobModel)
            .options(
                selectinload(ProcessingJobModel.document),
                selectinload(ProcessingJobModel.result),
                selectinload(ProcessingJobModel.verification),
                selectinload(ProcessingJobModel.logs),
            )
            .where(ProcessingJobModel.id == job_id)
        ).scalar_one_or_none()
        if orm_job is None:
            return None
        return _orm_to_job_record(orm_job)


def list_jobs(user_id: Optional[str] = None) -> list[JobRecord]:
    """Return saved jobs from PostgreSQL sorted newest-first, optionally filtered by user_id."""
    with get_db_session() as db:
        stmt = (
            select(ProcessingJobModel)
            .options(
                selectinload(ProcessingJobModel.document),
                selectinload(ProcessingJobModel.result),
                selectinload(ProcessingJobModel.verification),
                selectinload(ProcessingJobModel.logs),
            )
            .order_by(ProcessingJobModel.created_at.desc())
        )
        if user_id:
            stmt = stmt.where(ProcessingJobModel.user_id == user_id)
        orm_jobs = db.execute(stmt).scalars().all()
        return [_orm_to_job_record(j) for j in orm_jobs]


def save_generated_output_files(job: JobRecord) -> str:
    """Write generated accessible learning files persistently into storage/outputs/<job_id>/."""
    out_dir = OUTPUTS_DIR / job.id
    out_dir.mkdir(parents=True, exist_ok=True)
    res = job.results

    if res.summary:
        (out_dir / "summary.md").write_text(res.summary, encoding="utf-8")
    if res.simplified_notes:
        (out_dir / "simplified_notes.md").write_text(res.simplified_notes, encoding="utf-8")
    if res.dyslexia_friendly_text:
        (out_dir / "dyslexia_friendly.md").write_text(res.dyslexia_friendly_text, encoding="utf-8")
    if res.audio_script:
        (out_dir / "audio_script.txt").write_text(res.audio_script, encoding="utf-8")
    if res.image_descriptions:
        lines = [f"# Image Descriptions for {job.filename}\n"]
        for idx, img in enumerate(res.image_descriptions, start=1):
            lines.append(
                f"## Figure {idx} ({img.location})\n"
                f"- **Alt Text:** {img.alt_text}\n"
                f"- **Detailed Description:** {img.detailed_description}\n"
            )
        (out_dir / "image_descriptions.md").write_text("\n".join(lines), encoding="utf-8")

    return str(out_dir)


def delete_job(job_id: str) -> bool:
    """Delete a job + document record from PostgreSQL and clean up local uploaded artifacts."""
    with get_db_session() as db:
        orm_job = db.execute(
            select(ProcessingJobModel)
            .options(
                selectinload(ProcessingJobModel.document),
                selectinload(ProcessingJobModel.result),
            )
            .where(ProcessingJobModel.id == job_id)
        ).scalar_one_or_none()

        if orm_job is None:
            return False

        audio_filename = orm_job.result.audio_filename if orm_job.result else None
        doc = orm_job.document
        db.delete(orm_job)
        if doc is not None:
            db.delete(doc)

    for f in UPLOADS_DIR.glob(f"{job_id}_*"):
        f.unlink(missing_ok=True)

    img_dir = IMAGES_DIR / job_id
    if img_dir.exists():
        shutil.rmtree(img_dir, ignore_errors=True)

    out_dir = OUTPUTS_DIR / job_id
    if out_dir.exists():
        shutil.rmtree(out_dir, ignore_errors=True)

    if audio_filename:
        (AUDIO_DIR / audio_filename).unlink(missing_ok=True)
    for f in AUDIO_DIR.glob(f"{job_id}.*"):
        f.unlink(missing_ok=True)

    return True


def find_upload_path(job_id: str) -> Optional[Path]:
    """Locate the uploaded source document for a given job ID."""
    matches = list(UPLOADS_DIR.glob(f"{job_id}_*"))
    return matches[0] if matches else None
