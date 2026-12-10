"""Verification suite for AccessLearn: real checks vs mocked unit tests clearly separated."""

import asyncio
import io
import os
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
import pymupdf
from docx import Document
from pptx import Presentation
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import database
from app.agents import workflow as wf_module
from app.config import get_settings
from app.database import Base, check_database_connection
from app.main import app
from app.models import VerificationReport
from app.services.document_extractor import extract_document_content
from app.services.gemini_service import (
    _call_with_retry,
    chunk_document_text,
    format_gemini_error,
    test_gemini_connection,
)


def _make_sample_docx_bytes() -> bytes:
    doc = Document()
    doc.add_heading("Introduction to Accessible Computing", level=1)
    doc.add_paragraph(
        "Accessible learning materials ensure that every university student, including "
        "students with dyslexia, low vision, or auditory learning preferences, can engage "
        "with course concepts effectively."
    )
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_real_document_extraction():
    tmp_dir = Path(__file__).resolve().parent / "_tmp_extract"
    tmp_dir.mkdir(exist_ok=True)
    try:
        pdf_path = tmp_dir / "sample.pdf"
        pdf_doc = pymupdf.open()
        page = pdf_doc.new_page()
        page.insert_text((72, 72), "University Lecture: Neural Networks and Accessibility.")
        pdf_doc.save(str(pdf_path))
        pdf_doc.close()

        pdf_text, pdf_stats, _ = extract_document_content(pdf_path, ".pdf", "testpdf")
        assert "Neural Networks and Accessibility" in pdf_text
        assert pdf_stats.pages_or_slides == 1

        pptx_path = tmp_dir / "sample.pptx"
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = "Slide 1: Inclusive Design"
        slide.placeholders[1].text = "Clear typography improves reading comprehension."
        prs.save(str(pptx_path))

        pptx_text, pptx_stats, _ = extract_document_content(pptx_path, ".pptx", "testpptx")
        assert "Inclusive Design" in pptx_text
        assert pptx_stats.pages_or_slides == 1

        docx_path = tmp_dir / "sample.docx"
        docx_path.write_bytes(_make_sample_docx_bytes())
        docx_text, docx_stats, _ = extract_document_content(docx_path, ".docx", "testdocx")
        assert "Accessible learning materials ensure" in docx_text
        assert docx_stats.word_count > 10
    finally:
        for p in tmp_dir.glob("*"):
            p.unlink(missing_ok=True)
        tmp_dir.rmdir()


def test_chunking_and_retry_backoff():
    long_text = "\n\n".join(f"Paragraph {i}: " + ("word " * 120) for i in range(40))
    chunks = chunk_document_text(long_text, max_chars=5000, overlap=200)
    assert len(chunks) >= 2
    assert all(len(c) <= 5000 for c in chunks)

    # Transient error retries then succeeds
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("429 RESOURCE_EXHAUSTED rate limit")
        return "ok"

    assert _call_with_retry(flaky, max_retries=3, base_delay=0.01) == "ok"
    assert calls["n"] == 3

    # Non-retryable error fails immediately without extra retries
    auth_calls = {"n": 0}

    def bad_key():
        auth_calls["n"] += 1
        raise RuntimeError("401 API key not valid")

    try:
        _call_with_retry(bad_key, max_retries=3, base_delay=0.01)
        assert False, "Expected RuntimeError"
    except RuntimeError:
        assert auth_calls["n"] == 1

    # Explicit HTTP status error formatting (400, 401, 403, 429, 503)
    assert "HTTP 400" in format_gemini_error(RuntimeError("400 INVALID_ARGUMENT"), "gemini-2.5-flash")
    assert "HTTP 401" in format_gemini_error(RuntimeError("401 API key not valid"), "gemini-2.5-flash")
    assert "HTTP 403" in format_gemini_error(RuntimeError("403 PERMISSION_DENIED"), "gemini-2.5-flash")
    assert "HTTP 429" in format_gemini_error(RuntimeError("429 RESOURCE_EXHAUSTED"), "gemini-2.5-flash")
    assert "HTTP 503" in format_gemini_error(RuntimeError("503 UNAVAILABLE"), "gemini-2.5-flash")


async def test_api_health_and_no_silent_json_fallback():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        res = await client.get("/api/health")
        assert res.status_code == 200
        health = res.json()
        assert health["agents_count"] == 7

        agents_res = await client.get("/api/agents")
        assert agents_res.status_code == 200
        assert len(agents_res.json()["agents"]) == 7

        # Verify that when PostgreSQL is NOT connected, /api/jobs returns 503 (never silent JSON fallback)
        if not health["database_connected"]:
            jobs_res = await client.get("/api/jobs")
            assert jobs_res.status_code == 503
            assert "PostgreSQL" in jobs_res.json()["detail"]


async def test_unit_workflow_with_mocked_gemini_and_orm():
    """Unit test full SQLAlchemy ORM + 7-agent LangGraph + smart retry with mocked Gemini responses."""
    from app import db_models  # noqa: F401

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    def fake_factory():
        return engine, TestSession

    summary_calls = {"count": 0}
    simplification_calls = {"count": 0}

    def fake_summary(source_text: str, filename: str) -> str:
        summary_calls["count"] += 1
        return f"**Overview**\nMocked summary for {filename} ({len(source_text.split())} words)." + (" detail" * 25)

    def fake_simplify(source_text: str, filename: str) -> str:
        simplification_calls["count"] += 1
        if simplification_calls["count"] == 1:
            raise RuntimeError("Simulated Gemini failure on simplification stage")
        return f"**Plain-Language Guide**\nEasy English notes for {filename}." + (" clear" * 30)

    def fake_dyslexia_and_recs(
        source_text: str, simplified_notes: str, filename: str, image_count: int = 0
    ):
        return (
            "**Chunk 1**\nShort readable sentences for dyslexia support." + (" easy" * 25),
            ["Use 1.8x line spacing for lecture handouts.", "Provide high-contrast slide exports."],
        )

    def fake_script(summary: str, simplified_notes: str, filename: str) -> str:
        return "Welcome to the audio study guide for AccessLearn."

    def fake_audio(job_id: str, script: str):
        return f"/api/jobs/{job_id}/audio", f"{job_id}.mp3", "ready", None

    def fake_verify(**kwargs):
        return VerificationReport(
            overall_status="passed",
            score=100,
            checks=[],
            recommendations=[],
            summary="All mocked checks passed.",
        )

    class FakeSettings:
        has_gemini_key = True
        gemini_api_key = "test-key"
        gemini_model = "gemini-2.5-flash"
        database_url = "sqlite:///:memory:"
        has_database_url = True
        database_url_preview = "unit-test-memory"
        cors_origin_list = ["*"]

    with (
        patch.object(database, "_get_engine_and_factory", side_effect=fake_factory),
        patch("app.database.check_database_connection", return_value=(True, None)),
        patch("app.main.check_database_connection", return_value=(True, None)),
        patch("app.agents.workflow.get_settings", return_value=FakeSettings()),
        patch("app.agents.workflow.generate_summary", side_effect=fake_summary),
        patch("app.agents.workflow.generate_simplified_notes", side_effect=fake_simplify),
        patch("app.agents.workflow.generate_dyslexia_and_recommendations", side_effect=fake_dyslexia_and_recs),
        patch("app.agents.workflow.generate_audio_narration_script", side_effect=fake_script),
        patch("app.agents.workflow.synthesize_audio", side_effect=fake_audio),
        patch("app.agents.workflow.verify_accessibility_outputs", side_effect=fake_verify),
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            docx_bytes = _make_sample_docx_bytes()
            up_res = await client.post(
                "/api/materials/upload?auto_process=false",
                headers={"X-AccessLearn-User": "student-a"},
                files={
                    "file": (
                        "unit_test.docx",
                        docx_bytes,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
            assert up_res.status_code == 200
            assert up_res.json()["user_id"] == "student-a"
            job_id = up_res.json()["id"]

            try:
                # Run 1: fails at Simplification Agent after Document Reader + Summary succeed
                wf_module.run_conversion_workflow(job_id, force_all=False)
                r1 = await client.get(f"/api/jobs/{job_id}")
                assert r1.status_code == 200, r1.text
                j1 = r1.json()
                assert j1["status"] == "failed"
                assert summary_calls["count"] == 1
                assert next(a for a in j1["agents"] if a["id"] == "summary")["status"] == "completed"
                assert next(a for a in j1["agents"] if a["id"] == "simplification")["status"] == "failed"

                # Run 2 (smart retry, force_all=False): must NOT re-run Summary Agent, must complete remaining agents
                wf_module.run_conversion_workflow(job_id, force_all=False)
                r2 = await client.get(f"/api/jobs/{job_id}")
                assert r2.status_code == 200, r2.text
                j2 = r2.json()
                assert j2["status"] == "completed"
                assert summary_calls["count"] == 1  # Preserved successful stage!
                assert simplification_calls["count"] == 2
                assert all(a["status"] == "completed" for a in j2["agents"])
                assert len(j2["logs"]) >= 7
                assert len(j2["results"]["accessibility_recommendations"]) == 2
                assert j2["results"]["output_dir"] and Path(j2["results"]["output_dir"]).exists()
                assert (Path(j2["results"]["output_dir"]) / "summary.md").exists()

                # User-specific filtering
                u_a = await client.get("/api/jobs", headers={"X-AccessLearn-User": "student-a"})
                u_b = await client.get("/api/jobs", headers={"X-AccessLearn-User": "student-b"})
                assert any(j["id"] == job_id for j in u_a.json())
                assert all(j["id"] != job_id for j in u_b.json())

                # Verify approval persistence
                app_res = await client.put(
                    f"/api/jobs/{job_id}/approval",
                    json={"approval_status": "approved", "approved_by": "Dr. Tester"},
                )
                assert app_res.status_code == 200
                assert app_res.json()["results"]["verification"]["approval_status"] == "approved"
            finally:
                await client.delete(f"/api/jobs/{job_id}")


def report_real_integrations():
    settings = get_settings()
    db_ok, db_err = check_database_connection()
    print(f"[REAL CHECK] PostgreSQL ({settings.database_url_preview}): connected={db_ok}")
    if not db_ok:
        print(f"  -> PostgreSQL detail: {db_err}")

    gemini_res = test_gemini_connection()
    print(f"[REAL CHECK] Gemini ({gemini_res['model']}): ok={gemini_res['ok']}")
    if not gemini_res["ok"]:
        print(f"  -> Gemini detail: {gemini_res['error']}")
    else:
        print(f"  -> Gemini reply ({gemini_res['latency_ms']} ms): {gemini_res['response_text']}")


if __name__ == "__main__":
    print("1. Real document extraction tests (PDF, PPTX, DOCX)...", flush=True)
    test_real_document_extraction()
    print("   PASS: Real document extraction", flush=True)

    print("2. Chunking & retry backoff unit tests...", flush=True)
    test_chunking_and_retry_backoff()
    print("   PASS: Chunking & retry backoff", flush=True)

    print("3. API health & no-silent-JSON-fallback test...", flush=True)
    asyncio.run(test_api_health_and_no_silent_json_fallback())
    print("   PASS: API health & DB error transparency", flush=True)

    print("4. Mocked Gemini + SQLAlchemy ORM + LangGraph smart-retry unit test...", flush=True)
    asyncio.run(test_unit_workflow_with_mocked_gemini_and_orm())
    print("   PASS: Mocked 7-agent workflow & retry test", flush=True)

    print("5. Real external service checks (PostgreSQL & Gemini):", flush=True)
    report_real_integrations()
    print("UNIT_AND_EXTRACTION_TESTS_PASSED", flush=True)
