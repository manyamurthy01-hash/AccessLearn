"""FastAPI application entrypoint for AccessLearn with PostgreSQL and Gemini integration."""

import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from sqlalchemy.exc import SQLAlchemyError

from .agents.workflow import run_conversion_workflow
from .chat_routes import router as chat_router
from .config import AUDIO_DIR, BASE_DIR, IMAGES_DIR, UPLOADS_DIR, get_settings
from .database import DatabaseConnectionError, check_database_connection, init_database_tables
from .models import (
    AGENT_DEFINITIONS,
    ApprovalUpdateRequest,
    JobRecord,
    SettingsUpdateRequest,
    UpdateResultsRequest,
    build_initial_agents,
    utc_now_iso,
)
from .services.gemini_service import (
    FALLBACK_DISPLAY_MODELS,
    list_available_gemini_models,
    test_gemini_connection,
)
from .storage import (
    DEFAULT_USER_ID,
    delete_job,
    get_job,
    list_jobs,
    save_generated_output_files,
    save_job,
    update_verification_approval,
)


ALLOWED_EXTENSIONS = {".pdf", ".pptx", ".docx"}
MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB


def _sanitize_filename(name: str) -> str:
    base = Path(name or "document").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or "uploaded_material"


def _mask_key(key: str) -> str:
    stripped = (key or "").strip()
    if len(stripped) <= 8:
        return "configured" if stripped else ""
    return f"{stripped[:4]}...{stripped[-4:]}"


def _update_env_file(updates: dict[str, str]) -> None:
    """Safely update key=value lines in backend/.env without exposing keys to frontend."""
    env_path = BASE_DIR / ".env"
    existing_lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    remaining = dict(updates)
    new_lines: list[str] = []

    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            new_lines.append(line)
            continue
        k, _ = line.split("=", 1)
        key_name = k.strip()
        if key_name in remaining:
            new_lines.append(f"{key_name}={remaining.pop(key_name)}")
        else:
            new_lines.append(line)

    for key_name, val in remaining.items():
        new_lines.append(f"{key_name}={val}")

    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize PostgreSQL tables on startup when the database is reachable."""
    ok, _ = check_database_connection()
    if ok:
        try:
            init_database_tables()
        except Exception:
            pass
    yield


settings = get_settings()


app = FastAPI(
    title="AccessLearn API",
    description="University-level accessible learning-material conversion backend powered by PostgreSQL, LangGraph, and Google Gemini.",
    version="2.0.0",
    lifespan=lifespan
)

app.include_router(chat_router)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DatabaseConnectionError)
async def handle_db_config_error(_request: Request, exc: DatabaseConnectionError):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(SQLAlchemyError)
async def handle_sqlalchemy_error(_request: Request, exc: SQLAlchemyError):
    return JSONResponse(
        status_code=503,
        content={"detail": f"PostgreSQL database error: {exc}"},
    )


@app.get("/api/health")
def health_check() -> dict:
    """Return backend health, PostgreSQL connectivity, and safe Gemini configuration status."""
    current = get_settings()
    db_ok, db_error = check_database_connection()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "AccessLearn Backend",
        "database_connected": db_ok,
        "database_error": db_error,
        "database_preview": current.database_url_preview,
        "gemini_configured": current.has_gemini_key,
        "gemini_key_preview": _mask_key(current.gemini_api_key) if current.has_gemini_key else None,
        "gemini_model": current.gemini_model,
        "supported_formats": sorted(ALLOWED_EXTENSIONS),
        "agents_count": len(AGENT_DEFINITIONS),
    }


@app.get("/api/agents")
def get_agent_definitions() -> dict:
    """Return the fixed definitions of the seven cooperating agents."""
    return {"agents": AGENT_DEFINITIONS}


@app.get("/api/settings")
def read_settings() -> dict:
    """Return non-secret environment configuration for the Settings page."""
    current = get_settings()
    db_ok, db_error = check_database_connection()
    models = list(FALLBACK_DISPLAY_MODELS)
    models_verified = False
    if current.has_gemini_key:
        try:
            models = list_available_gemini_models(force_refresh=False)
            models_verified = True
        except Exception:
            models = list(FALLBACK_DISPLAY_MODELS)

    return {
        "database_connected": db_ok,
        "database_error": db_error,
        "database_preview": current.database_url_preview,
        "gemini_configured": current.has_gemini_key,
        "gemini_key_preview": _mask_key(current.gemini_api_key) if current.has_gemini_key else None,
        "gemini_model": current.gemini_model,
        "available_models": models,
        "models_verified": models_verified,
    }


@app.put("/api/settings")
def update_settings(payload: SettingsUpdateRequest) -> dict:
    """Update backend/.env locally. Never returns the raw API key."""
    updates: dict[str, str] = {}
    if payload.gemini_model is not None and payload.gemini_model.strip():
        updates["GEMINI_MODEL"] = payload.gemini_model.strip()
    if payload.gemini_api_key is not None:
        updates["GEMINI_API_KEY"] = payload.gemini_api_key.strip()

    if updates:
        _update_env_file(updates)

    current = get_settings()
    return {
        "saved": True,
        "gemini_configured": current.has_gemini_key,
        "gemini_key_preview": _mask_key(current.gemini_api_key) if current.has_gemini_key else None,
        "gemini_model": current.gemini_model,
    }


@app.post("/api/settings/test-gemini")
def run_gemini_connection_test() -> dict:
    """Run a lightweight real prompt test against Google Gemini using backend/.env."""
    return test_gemini_connection()


@app.post("/api/materials/upload", response_model=JobRecord)
async def upload_material(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    auto_process: bool = Query(default=True),
    x_accesslearn_user: str | None = Header(default=None),
) -> JobRecord:
    """Upload a PDF, PPTX, or DOCX learning material, persist to PostgreSQL, and optionally start workflow."""
    db_ok, db_error = check_database_connection()
    if not db_ok:
        raise HTTPException(status_code=503, detail=db_error or "PostgreSQL is not connected.")

    original_name = Path(file.filename or "").name
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext or 'unknown'}'. Please upload a PDF, PPTX, or DOCX file.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds maximum allowed size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )

    job_id = uuid.uuid4().hex[:12]
    safe_name = _sanitize_filename(original_name)
    stored_path = UPLOADS_DIR / f"{job_id}_{safe_name}"
    stored_path.write_bytes(content)

    user_id = (x_accesslearn_user or "").strip() or DEFAULT_USER_ID
    job = JobRecord(
        id=job_id,
        user_id=user_id,
        filename=original_name,
        file_type=ext,
        file_size_bytes=len(content),
        uploaded_at=utc_now_iso(),
        status="processing" if auto_process else "uploaded",
        current_stage="Queued for 7-agent workflow" if auto_process else "Uploaded – ready to process",
        agents=build_initial_agents(),
    )
    saved = save_job(job, storage_path=str(stored_path))

    if auto_process:
        background_tasks.add_task(run_conversion_workflow, job_id, False)

    return saved


@app.post("/api/jobs/{job_id}/process", response_model=JobRecord)
def start_or_reprocess_job(
    job_id: str,
    background_tasks: BackgroundTasks,
    force_all: bool = Query(default=False),
) -> JobRecord:
    """Trigger or retry the seven-agent LangGraph pipeline without repeating successful stages unless force_all=true."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.status == "processing":
        return job

    job.status = "processing"
    job.error = None
    job.current_stage = "Queued for 7-agent workflow"
    if force_all:
        job.agents = build_initial_agents()
    saved = save_job(job)

    background_tasks.add_task(run_conversion_workflow, job_id, force_all)
    return saved


@app.get("/api/jobs", response_model=list[JobRecord])
def get_all_jobs(x_accesslearn_user: str | None = Header(default=None)) -> list[JobRecord]:
    """List uploaded materials and conversion jobs newest-first from PostgreSQL."""
    user_id = (x_accesslearn_user or "").strip() or None
    return list_jobs(user_id=user_id)


@app.get("/api/jobs/{job_id}", response_model=JobRecord)
def get_single_job(job_id: str) -> JobRecord:
    """Fetch a single job with live seven-agent statuses and generated outputs from PostgreSQL."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@app.put("/api/jobs/{job_id}/results", response_model=JobRecord)
def update_job_results(job_id: str, payload: UpdateResultsRequest) -> JobRecord:
    """Persist user edits made on the Results page to PostgreSQL."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    if payload.summary is not None:
        job.results.summary = payload.summary
    if payload.simplified_notes is not None:
        job.results.simplified_notes = payload.simplified_notes
    if payload.dyslexia_friendly_text is not None:
        job.results.dyslexia_friendly_text = payload.dyslexia_friendly_text
    if payload.audio_script is not None:
        job.results.audio_script = payload.audio_script
    if payload.image_descriptions is not None:
        job.results.image_descriptions = payload.image_descriptions

    job.results.edited_at = utc_now_iso()
    try:
        job.results.output_dir = save_generated_output_files(job)
    except Exception:
        pass
    return save_job(job)


@app.put("/api/jobs/{job_id}/approval", response_model=JobRecord)
def update_job_approval(job_id: str, payload: ApprovalUpdateRequest) -> JobRecord:
    """Persist reviewer approval status for a verification report in PostgreSQL."""
    updated = update_verification_approval(
        job_id=job_id,
        approval_status=payload.approval_status,
        approved_by=payload.approved_by,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Job not found.")
    return updated


@app.delete("/api/jobs/{job_id}")
def remove_job(job_id: str) -> dict:
    """Delete an uploaded material and all generated outputs from PostgreSQL and disk."""
    deleted = delete_job(job_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Job not found.")
    return {"deleted": True, "id": job_id}


@app.get("/api/jobs/{job_id}/images/{filename}")
def get_extracted_image(job_id: str, filename: str) -> FileResponse:
    """Serve an extracted image belonging to a job."""
    safe_name = Path(filename).name
    img_path = IMAGES_DIR / job_id / safe_name
    if not img_path.exists():
        raise HTTPException(status_code=404, detail="Image not found.")
    return FileResponse(path=str(img_path), media_type="image/png", filename=safe_name)


@app.get("/api/jobs/{job_id}/audio")
def get_job_audio(job_id: str, download: bool = Query(default=False)) -> FileResponse:
    """Stream or download the synthesized accessible audio file."""
    job = get_job(job_id)
    if not job or not job.results.audio_filename:
        raise HTTPException(status_code=404, detail="Audio file not available for this job.")

    audio_path = AUDIO_DIR / job.results.audio_filename
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail="Audio file missing from disk.")

    media_type = "audio/mpeg" if audio_path.suffix.lower() == ".mp3" else "audio/wav"
    headers = (
        {"Content-Disposition": f'attachment; filename="{Path(job.filename).stem}_accessible{audio_path.suffix}"'}
        if download
        else {}
    )
    return FileResponse(path=str(audio_path), media_type=media_type, headers=headers)


@app.get("/api/jobs/{job_id}/download")
def download_accessible_bundle(
    job_id: str,
    section: str = Query(default="all"),
) -> PlainTextResponse:
    """Download an individual accessible output or complete Markdown study pack."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    stem = Path(job.filename).stem
    res = job.results

    if section == "summary":
        content = res.summary or "No summary generated yet."
        out_name = f"{stem}_summary.md"
    elif section == "simplified":
        content = res.simplified_notes or "No simplified notes generated yet."
        out_name = f"{stem}_simplified_notes.md"
    elif section == "dyslexia":
        content = res.dyslexia_friendly_text or "No dyslexia-friendly edition generated yet."
        out_name = f"{stem}_dyslexia_friendly.md"
    elif section == "audio_script":
        content = res.audio_script or "No audio narration script generated yet."
        out_name = f"{stem}_audio_script.txt"
    elif section == "images":
        if not res.image_descriptions:
            content = "No embedded images were found in this document."
        else:
            lines = [f"# Image Descriptions for {job.filename}\n"]
            for idx, img in enumerate(res.image_descriptions, start=1):
                lines.append(
                    f"## Figure {idx} ({img.location})\n"
                    f"- **Alt Text:** {img.alt_text}\n"
                    f"- **Detailed Description:** {img.detailed_description}\n"
                )
            content = "\n".join(lines)
        out_name = f"{stem}_image_descriptions.md"
    else:
        img_section = "No embedded images detected in this document."
        if res.image_descriptions:
            img_section = "\n\n".join(
                f"### Figure {i} ({img.location})\n**Alt Text:** {img.alt_text}\n\n{img.detailed_description}"
                for i, img in enumerate(res.image_descriptions, start=1)
            )
        ver_summary = (
            f"Score: {res.verification.score}% ({res.verification.overall_status}, "
            f"Approval: {res.verification.approval_status})\n{res.verification.summary}"
            if res.verification
            else "Verification has not completed."
        )
        content = (
            f"# AccessLearn Accessible Study Pack: {job.filename}\n\n"
            f"- **Uploaded:** {job.uploaded_at}\n"
            f"- **Document Stats:** {job.document_stats.word_count} words, "
            f"{job.document_stats.pages_or_slides} {job.document_stats.unit_label}, "
            f"{job.document_stats.image_count} image(s)\n\n"
            f"---\n\n## 1. Academic Summary\n\n{res.summary or 'Not generated.'}\n\n"
            f"---\n\n## 2. Easy-English Simplified Notes\n\n{res.simplified_notes or 'Not generated.'}\n\n"
            f"---\n\n## 3. Dyslexia-Friendly Edition\n\n{res.dyslexia_friendly_text or 'Not generated.'}\n\n"
            f"---\n\n## 4. Image Descriptions\n\n{img_section}\n\n"
            f"---\n\n## 5. Audio Narration Script\n\n{res.audio_script or 'Not generated.'}\n\n"
            f"---\n\n## 6. Verification Report\n\n{ver_summary}\n"
        )
        out_name = f"{stem}_accessible_pack.md"

    return PlainTextResponse(
        content=content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{out_name}"'},
    )
