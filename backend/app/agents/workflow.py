"""LangGraph seven-agent orchestration pipeline with PostgreSQL persistence and smart stage retry."""

import time
from pathlib import Path
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from ..config import IMAGES_DIR, get_settings
from ..models import AgentStatusValue, JobRecord
from ..services.audio_service import synthesize_audio
from ..services.document_extractor import extract_document_content
from ..services.gemini_service import (
    GeminiConfigError,
    GeminiProcessingError,
    describe_image_with_gemini,
    generate_audio_narration_script,
    generate_dyslexia_and_recommendations,
    generate_simplified_notes,
    generate_summary,
    verify_accessibility_outputs,
)
from ..storage import (
    append_agent_log,
    find_upload_path,
    get_job,
    save_generated_output_files,
    save_job,
)


class AccessLearnState(TypedDict, total=False):
    """Shared state passed across the seven LangGraph agent nodes."""

    job_id: str
    force_all: bool
    reused_stages: list[str]
    file_path: str
    file_type: str
    filename: str
    extracted_text: str
    summary: str
    simplified_notes: str
    dyslexia_friendly_text: str
    audio_script: str
    image_count: int
    described_images: int
    audio_ready: bool
    fatal_error: str
    pipeline_started_perf: float


def _stage_has_valid_output(job: JobRecord, agent_id: str) -> bool:
    """Verify that a previously completed agent actually persisted valid output in PostgreSQL."""
    agent = next((a for a in job.agents if a.id == agent_id), None)
    if not agent or agent.status != "completed":
        return False

    res = job.results
    if agent_id == "document_reader":
        return bool(res.extracted_text.strip())
    if agent_id == "summary":
        return bool(res.summary.strip())
    if agent_id == "simplification":
        return bool(res.simplified_notes.strip())
    if agent_id == "accessibility":
        if not res.dyslexia_friendly_text.strip():
            return False
        if res.image_descriptions:
            return all(img.status == "described" for img in res.image_descriptions)
        return True
    if agent_id == "audio":
        return res.audio_status == "ready" and bool(res.audio_script.strip())
    return False


def _update_agent(
    job_id: str,
    agent_id: str,
    status: AgentStatusValue,
    detail: str,
    error: str | None = None,
    duration_ms: int | None = None,
    current_stage: str | None = None,
    log_level: str = "info",
    record_log: bool = True,
) -> None:
    """Update a single agent's persisted state in PostgreSQL and optionally record an execution log."""
    from ..models import utc_now_iso

    job = get_job(job_id)
    if not job:
        return

    now = utc_now_iso()
    agent_name = agent_id
    for agent in job.agents:
        if agent.id == agent_id:
            agent_name = agent.name
            agent.status = status
            agent.detail = detail
            agent.error = error
            if status == "running" and not agent.started_at:
                agent.started_at = now
            if status in ("completed", "failed", "skipped"):
                agent.completed_at = now
            if duration_ms is not None:
                agent.duration_ms = duration_ms
            break

    if current_stage:
        job.current_stage = current_stage

    save_job(job)
    if record_log:
        append_agent_log(
            job_id=job_id,
            agent_id=agent_id,
            agent_name=agent_name,
            status=status,
            message=detail if not error else f"{detail} ({error})",
            level=log_level,
            error=error,
            duration_ms=duration_ms,
        )


def _mark_remaining_skipped(job_id: str, from_agent_ids: list[str], reason: str) -> None:
    """Mark downstream uncompleted agents as skipped when an earlier critical step fails."""
    from ..models import utc_now_iso

    job = get_job(job_id)
    if not job:
        return
    now = utc_now_iso()
    for agent in job.agents:
        if agent.id in from_agent_ids and agent.status in ("idle", "queued"):
            agent.status = "skipped"
            agent.detail = reason
            agent.completed_at = now
    save_job(job)


def _supervisor_start_node(state: AccessLearnState) -> AccessLearnState:
    from ..models import utc_now_iso

    job_id = state["job_id"]
    force_all = bool(state.get("force_all", False))
    started = time.perf_counter()

    job = get_job(job_id)
    if not job:
        return {"fatal_error": f"Job '{job_id}' not found in PostgreSQL."}

    now = utc_now_iso()
    job.status = "processing"
    job.error = None
    job.current_stage = "Supervisor Agent initializing workflow"

    reused_stages: list[str] = []
    stage_order = ["document_reader", "summary", "simplification", "accessibility", "audio"]
    if not force_all:
        for sid in stage_order:
            if _stage_has_valid_output(job, sid):
                reused_stages.append(sid)
            else:
                break  # Once a stage needs running, downstream stages run cleanly after it

    for agent in job.agents:
        if agent.id == "supervisor":
            agent.status = "running"
            agent.started_at = now
            agent.completed_at = None
            agent.duration_ms = None
            agent.error = None
            agent.detail = (
                f"Coordinating 7-agent workflow (reusing {len(reused_stages)} completed stage(s))."
                if reused_stages
                else "Validating uploaded document and queuing 6 specialist agents."
            )
        elif agent.id in reused_stages:
            # Keep completed status intact for smart retry
            continue
        else:
            agent.status = "queued"
            agent.started_at = None
            agent.completed_at = None
            agent.duration_ms = None
            agent.error = None
            agent.detail = "Queued by Supervisor Agent."

    save_job(job)
    append_agent_log(
        job_id=job_id,
        agent_id="supervisor",
        agent_name="Supervisor Agent",
        status="running",
        message=(
            f"Started workflow for '{job.filename}' "
            f"(force_all={force_all}, reused_stages={reused_stages or 'none'})."
        ),
    )

    upload_path = find_upload_path(job_id)
    if not upload_path or not upload_path.exists():
        msg = "Uploaded source file could not be found in storage."
        _update_agent(job_id, "supervisor", "failed", msg, error=msg, log_level="error")
        _mark_remaining_skipped(
            job_id,
            ["document_reader", "summary", "simplification", "accessibility", "audio", "verification"],
            "Skipped because source file was missing.",
        )
        return {"fatal_error": msg, "pipeline_started_perf": started}

    described_count = sum(
        1 for img in job.results.image_descriptions if img.status == "described"
    )
    return {
        "file_path": str(upload_path),
        "file_type": job.file_type,
        "filename": job.filename,
        "reused_stages": reused_stages,
        "extracted_text": job.results.extracted_text,
        "summary": job.results.summary,
        "simplified_notes": job.results.simplified_notes,
        "dyslexia_friendly_text": job.results.dyslexia_friendly_text,
        "audio_script": job.results.audio_script,
        "image_count": job.document_stats.image_count,
        "described_images": described_count,
        "audio_ready": job.results.audio_status == "ready",
        "pipeline_started_perf": started,
    }


def _check_gemini_or_halt(job_id: str, pending_agents: list[str]) -> str | None:
    settings = get_settings()
    if settings.has_gemini_key:
        return None
    err = (
        "GEMINI_API_KEY is not configured in backend/.env (or Settings). "
        "Real document extraction succeeded, but Gemini AI agents cannot run without an API key."
    )
    _update_agent(
        job_id,
        "supervisor",
        "failed",
        "Paused: Gemini API key is missing.",
        error=err,
        current_stage="Missing GEMINI_API_KEY",
        log_level="error",
    )
    _mark_remaining_skipped(
        job_id,
        pending_agents,
        "Requires GEMINI_API_KEY in backend/.env or Settings.",
    )
    return err


def _document_reader_node(state: AccessLearnState) -> AccessLearnState:
    job_id = state["job_id"]

    if "document_reader" in state.get("reused_stages", []):
        append_agent_log(
            job_id=job_id,
            agent_id="document_reader",
            agent_name="Document Reader Agent",
            status="completed",
            message="Reused previously extracted document content from PostgreSQL.",
        )
        err = _check_gemini_or_halt(
            job_id, ["summary", "simplification", "accessibility", "audio", "verification"]
        )
        return {"fatal_error": err} if err else {}

    t0 = time.perf_counter()
    _update_agent(
        job_id,
        "document_reader",
        "running",
        f"Extracting text and embedded images from {state['filename']}...",
        current_stage="Document Reader Agent extracting content",
    )

    try:
        text, stats, images = extract_document_content(
            file_path=Path(state["file_path"]),
            file_type=state["file_type"],
            job_id=job_id,
        )
        job = get_job(job_id)
        if job:
            job.document_stats = stats
            job.results.extracted_text = text
            job.results.image_descriptions = images
            save_job(job)

        duration = int((time.perf_counter() - t0) * 1000)
        detail = (
            f"Extracted {stats.word_count:,} words across {stats.pages_or_slides} "
            f"{stats.unit_label} and {stats.image_count} image(s)."
        )
        _update_agent(
            job_id,
            "document_reader",
            "completed",
            detail,
            duration_ms=duration,
        )

        err = _check_gemini_or_halt(
            job_id, ["summary", "simplification", "accessibility", "audio", "verification"]
        )
        if err:
            return {
                "extracted_text": text,
                "image_count": stats.image_count,
                "fatal_error": err,
            }

        return {
            "extracted_text": text,
            "image_count": stats.image_count,
        }

    except Exception as exc:
        duration = int((time.perf_counter() - t0) * 1000)
        err = str(exc)
        _update_agent(
            job_id,
            "document_reader",
            "failed",
            "Failed to extract document content.",
            error=err,
            duration_ms=duration,
            log_level="error",
        )
        _mark_remaining_skipped(
            job_id,
            ["summary", "simplification", "accessibility", "audio", "verification"],
            "Skipped because document extraction failed.",
        )
        return {"fatal_error": err}


def _summary_node(state: AccessLearnState) -> AccessLearnState:
    job_id = state["job_id"]

    if "summary" in state.get("reused_stages", []):
        append_agent_log(
            job_id=job_id,
            agent_id="summary",
            agent_name="Summary Agent",
            status="completed",
            message="Reused previously generated summary from PostgreSQL.",
        )
        return {}

    t0 = time.perf_counter()
    _update_agent(
        job_id,
        "summary",
        "running",
        "Generating concise academic summary with Google Gemini...",
        current_stage="Summary Agent generating summary",
    )
    _update_agent(
        job_id,
        "supervisor",
        "running",
        "Coordinating AI generation: Summary Agent is active.",
        record_log=False,
    )

    try:
        summary_text = generate_summary(state.get("extracted_text", ""), state["filename"])
        job = get_job(job_id)
        if job:
            job.results.summary = summary_text
            save_job(job)

        duration = int((time.perf_counter() - t0) * 1000)
        _update_agent(
            job_id,
            "summary",
            "completed",
            f"Generated {len(summary_text.split()):,}-word structured academic summary.",
            duration_ms=duration,
        )
        return {"summary": summary_text}
    except (GeminiConfigError, GeminiProcessingError, Exception) as exc:
        duration = int((time.perf_counter() - t0) * 1000)
        err = str(exc)
        _update_agent(
            job_id,
            "summary",
            "failed",
            "Summary generation failed.",
            error=err,
            duration_ms=duration,
            log_level="error",
        )
        _mark_remaining_skipped(
            job_id,
            ["simplification", "accessibility", "audio", "verification"],
            "Skipped due to upstream Gemini API error.",
        )
        return {"fatal_error": err}


def _simplification_node(state: AccessLearnState) -> AccessLearnState:
    job_id = state["job_id"]

    if "simplification" in state.get("reused_stages", []):
        append_agent_log(
            job_id=job_id,
            agent_id="simplification",
            agent_name="Simplification Agent",
            status="completed",
            message="Reused previously generated Easy-English notes from PostgreSQL.",
        )
        return {}

    t0 = time.perf_counter()
    _update_agent(
        job_id,
        "simplification",
        "running",
        "Creating easy-English study notes and key-term glossary...",
        current_stage="Simplification Agent creating easy-English notes",
    )
    _update_agent(
        job_id,
        "supervisor",
        "running",
        "Coordinating AI generation: Simplification Agent is active.",
        record_log=False,
    )

    try:
        simplified = generate_simplified_notes(state.get("extracted_text", ""), state["filename"])
        job = get_job(job_id)
        if job:
            job.results.simplified_notes = simplified
            save_job(job)

        duration = int((time.perf_counter() - t0) * 1000)
        _update_agent(
            job_id,
            "simplification",
            "completed",
            f"Created {len(simplified.split()):,}-word easy-English guide and glossary.",
            duration_ms=duration,
        )
        return {"simplified_notes": simplified}
    except (GeminiConfigError, GeminiProcessingError, Exception) as exc:
        duration = int((time.perf_counter() - t0) * 1000)
        err = str(exc)
        _update_agent(
            job_id,
            "simplification",
            "failed",
            "Easy-English simplification failed.",
            error=err,
            duration_ms=duration,
            log_level="error",
        )
        _mark_remaining_skipped(
            job_id,
            ["accessibility", "audio", "verification"],
            "Skipped due to upstream error.",
        )
        return {"fatal_error": err}


def _accessibility_node(state: AccessLearnState) -> AccessLearnState:
    job_id = state["job_id"]

    if "accessibility" in state.get("reused_stages", []):
        append_agent_log(
            job_id=job_id,
            agent_id="accessibility",
            agent_name="Accessibility Agent",
            status="completed",
            message="Reused previously generated dyslexia-friendly content and image descriptions.",
        )
        return {}

    t0 = time.perf_counter()
    _update_agent(
        job_id,
        "accessibility",
        "running",
        "Preparing dyslexia-friendly edition and analyzing extracted images...",
        current_stage="Accessibility Agent adapting layout & describing images",
    )
    _update_agent(
        job_id,
        "supervisor",
        "running",
        "Coordinating accessibility formatting & image descriptions.",
        record_log=False,
    )

    try:
        dyslexia_text, recommendations = generate_dyslexia_and_recommendations(
            source_text=state.get("extracted_text", ""),
            simplified_notes=state.get("simplified_notes", ""),
            filename=state["filename"],
            image_count=state.get("image_count", 0),
        )

        job = get_job(job_id)
        described_count = 0
        image_errors = 0

        if job:
            job.results.dyslexia_friendly_text = dyslexia_text
            job.results.accessibility_recommendations = recommendations
            for img_item in job.results.image_descriptions:
                if img_item.status == "described" and not state.get("force_all", False):
                    described_count += 1
                    continue
                img_path = IMAGES_DIR / job_id / img_item.filename
                if not img_path.exists():
                    img_item.status = "error"
                    img_item.error = "Extracted image file not found on disk."
                    image_errors += 1
                    continue
                try:
                    alt_text, detailed = describe_image_with_gemini(
                        image_path=img_path,
                        location=img_item.location,
                        filename=state["filename"],
                    )
                    img_item.alt_text = alt_text
                    img_item.detailed_description = detailed
                    img_item.status = "described"
                    img_item.error = None
                    described_count += 1
                except Exception as img_exc:
                    img_item.status = "error"
                    img_item.error = str(img_exc)
                    image_errors += 1
            save_job(job)

        total_imgs = state.get("image_count", 0)
        if total_imgs == 0:
            img_msg = "No embedded images found in document."
        else:
            img_msg = f"Described {described_count}/{total_imgs} extracted image(s)."
            if image_errors:
                img_msg += f" ({image_errors} image error(s))."

        duration = int((time.perf_counter() - t0) * 1000)
        _update_agent(
            job_id,
            "accessibility",
            "completed",
            f"Prepared dyslexia-friendly reading edition. {img_msg}",
            duration_ms=duration,
        )
        return {
            "dyslexia_friendly_text": dyslexia_text,
            "described_images": described_count,
        }
    except (GeminiConfigError, GeminiProcessingError, Exception) as exc:
        duration = int((time.perf_counter() - t0) * 1000)
        err = str(exc)
        _update_agent(
            job_id,
            "accessibility",
            "failed",
            "Accessibility adaptation failed.",
            error=err,
            duration_ms=duration,
            log_level="error",
        )
        _mark_remaining_skipped(
            job_id,
            ["audio", "verification"],
            "Skipped due to upstream error.",
        )
        return {"fatal_error": err}


def _audio_node(state: AccessLearnState) -> AccessLearnState:
    job_id = state["job_id"]

    if "audio" in state.get("reused_stages", []):
        append_agent_log(
            job_id=job_id,
            agent_id="audio",
            agent_name="Audio Agent",
            status="completed",
            message="Reused previously synthesized audio output from PostgreSQL.",
        )
        return {}

    t0 = time.perf_counter()
    _update_agent(
        job_id,
        "audio",
        "running",
        "Writing spoken narration script and synthesizing accessible audio...",
        current_stage="Audio Agent generating accessible audio",
    )
    _update_agent(
        job_id,
        "supervisor",
        "running",
        "Coordinating audio narration synthesis.",
        record_log=False,
    )

    try:
        script = generate_audio_narration_script(
            summary=state.get("summary", ""),
            simplified_notes=state.get("simplified_notes", ""),
            filename=state["filename"],
        )
        audio_url, audio_filename, audio_status, audio_error = synthesize_audio(job_id, script)

        job = get_job(job_id)
        if job:
            job.results.audio_script = script
            job.results.audio_url = audio_url
            job.results.audio_filename = audio_filename
            job.results.audio_status = "ready" if audio_status == "ready" else "error"
            job.results.audio_error = audio_error
            save_job(job)

        duration = int((time.perf_counter() - t0) * 1000)
        if audio_status == "ready":
            _update_agent(
                job_id,
                "audio",
                "completed",
                f"Generated {len(script.split()):,}-word narration script and playable audio ({audio_filename}).",
                duration_ms=duration,
            )
            return {"audio_script": script, "audio_ready": True}

        _update_agent(
            job_id,
            "audio",
            "failed",
            "Narration script created, but audio synthesis failed.",
            error=audio_error,
            duration_ms=duration,
            log_level="warning",
        )
        return {"audio_script": script, "audio_ready": False}
    except Exception as exc:
        duration = int((time.perf_counter() - t0) * 1000)
        err = str(exc)
        job = get_job(job_id)
        if job:
            job.results.audio_status = "error"
            job.results.audio_error = err
            save_job(job)
        _update_agent(
            job_id,
            "audio",
            "failed",
            "Audio narration generation failed.",
            error=err,
            duration_ms=duration,
            log_level="warning",
        )
        return {"audio_ready": False}


def _verification_node(state: AccessLearnState) -> AccessLearnState:
    job_id = state["job_id"]
    t0 = time.perf_counter()
    _update_agent(
        job_id,
        "verification",
        "running",
        "Auditing generated outputs for completeness, consistency, and accessibility...",
        current_stage="Verification Agent auditing outputs",
    )

    try:
        report = verify_accessibility_outputs(
            source_text=state.get("extracted_text", ""),
            summary=state.get("summary", ""),
            simplified_notes=state.get("simplified_notes", ""),
            dyslexia_text=state.get("dyslexia_friendly_text", ""),
            image_count=state.get("image_count", 0),
            described_images=state.get("described_images", 0),
            audio_ready=bool(state.get("audio_ready", False)),
        )
        job = get_job(job_id)
        if job:
            # Preserve existing manual approval if already reviewed and re-verified
            if job.results.verification and job.results.verification.approval_status != "pending":
                report.approval_status = job.results.verification.approval_status
                report.approved_by = job.results.verification.approved_by
                report.approved_at = job.results.verification.approved_at
            job.results.verification = report
            save_job(job)

        duration = int((time.perf_counter() - t0) * 1000)
        if report.overall_status == "incomplete":
            err = f"Verification found incomplete outputs ({report.score}%). {report.summary}"
            _update_agent(
                job_id,
                "verification",
                "failed",
                f"Quality score: {report.score}% (incomplete).",
                error=err,
                duration_ms=duration,
                log_level="error",
            )
            return {"fatal_error": err}

        _update_agent(
            job_id,
            "verification",
            "completed",
            f"Quality score: {report.score}% ({report.overall_status}). {report.summary}",
            duration_ms=duration,
            log_level="warning" if report.overall_status == "warnings" else "info",
        )
    except Exception as exc:
        duration = int((time.perf_counter() - t0) * 1000)
        err = str(exc)
        _update_agent(
            job_id,
            "verification",
            "failed",
            "Verification audit failed.",
            error=err,
            duration_ms=duration,
            log_level="error",
        )
        return {"fatal_error": err}
    return {}


def _supervisor_finish_node(state: AccessLearnState) -> AccessLearnState:
    job_id = state["job_id"]
    job = get_job(job_id)
    if not job:
        return {}

    total_ms = int((time.perf_counter() - state.get("pipeline_started_perf", time.perf_counter())) * 1000)
    fatal_error = state.get("fatal_error", "").strip()

    try:
        if any(
            [
                job.results.summary,
                job.results.simplified_notes,
                job.results.dyslexia_friendly_text,
                job.results.audio_script,
            ]
        ):
            job.results.output_dir = save_generated_output_files(job)
    except Exception:
        pass

    if fatal_error:
        job.status = "failed"
        job.error = fatal_error
        job.current_stage = "Workflow stopped with error"
        save_job(job)
        _update_agent(
            job_id,
            "supervisor",
            "failed",
            "Workflow halted due to an error.",
            error=fatal_error,
            duration_ms=total_ms,
            current_stage="Workflow stopped with error",
            log_level="error",
        )
    else:
        job.status = "completed"
        job.error = None
        job.current_stage = "All accessible outputs ready"
        save_job(job)
        _update_agent(
            job_id,
            "supervisor",
            "completed",
            "Successfully coordinated all 7 agents and persisted accessible learning formats.",
            duration_ms=total_ms,
            current_stage="All accessible outputs ready",
        )
    return {}


def _route_if_ok(next_node: str) -> Callable[[AccessLearnState], str]:
    def router(state: AccessLearnState) -> str:
        if state.get("fatal_error"):
            return "supervisor_finish"
        return next_node

    return router


def build_accesslearn_graph():
    """Compile the seven-agent LangGraph StateGraph workflow."""
    graph = StateGraph(AccessLearnState)

    graph.add_node("supervisor_start", _supervisor_start_node)
    graph.add_node("document_reader", _document_reader_node)
    graph.add_node("summary_agent", _summary_node)
    graph.add_node("simplification_agent", _simplification_node)
    graph.add_node("accessibility_agent", _accessibility_node)
    graph.add_node("audio_agent", _audio_node)
    graph.add_node("verification_agent", _verification_node)
    graph.add_node("supervisor_finish", _supervisor_finish_node)

    graph.add_edge(START, "supervisor_start")
    graph.add_conditional_edges(
        "supervisor_start",
        _route_if_ok("document_reader"),
        {"document_reader": "document_reader", "supervisor_finish": "supervisor_finish"},
    )
    graph.add_conditional_edges(
        "document_reader",
        _route_if_ok("summary_agent"),
        {"summary_agent": "summary_agent", "supervisor_finish": "supervisor_finish"},
    )
    graph.add_conditional_edges(
        "summary_agent",
        _route_if_ok("simplification_agent"),
        {"simplification_agent": "simplification_agent", "supervisor_finish": "supervisor_finish"},
    )
    graph.add_conditional_edges(
        "simplification_agent",
        _route_if_ok("accessibility_agent"),
        {"accessibility_agent": "accessibility_agent", "supervisor_finish": "supervisor_finish"},
    )
    graph.add_conditional_edges(
        "accessibility_agent",
        _route_if_ok("audio_agent"),
        {"audio_agent": "audio_agent", "supervisor_finish": "supervisor_finish"},
    )
    graph.add_edge("audio_agent", "verification_agent")
    graph.add_edge("verification_agent", "supervisor_finish")
    graph.add_edge("supervisor_finish", END)

    return graph.compile()


ACCESSLEARN_WORKFLOW = build_accesslearn_graph()


def run_conversion_workflow(job_id: str, force_all: bool = False) -> None:
    """Execute the compiled workflow and persist unexpected failures."""
    try:
        ACCESSLEARN_WORKFLOW.invoke(
            {"job_id": job_id, "force_all": force_all}
        )
    except Exception as exc:
        error_message = f"Unexpected workflow failure: {exc}"
        try:
            job = get_job(job_id)
            if job:
                job.status = "failed"
                job.error = error_message
                job.current_stage = "Workflow failed"
                save_job(job)

            _update_agent(
                job_id,
                "supervisor",
                "failed",
                "Supervisor stopped because the workflow encountered an unexpected error.",
                error=error_message,
                current_stage="Workflow failed",
                log_level="error",
            )
        except Exception:
            import traceback
            traceback.print_exc()
        raise
