"""Google Gemini API client wrapper with model verification, chunking, timeouts, and retries."""

import hashlib
import json
import random
import re
import time
from pathlib import Path
from typing import Callable, TypeVar

from google import genai
from google.genai import types

from ..config import get_settings
from ..models import VerificationCheck, VerificationReport


class GeminiConfigError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing or invalid."""


class GeminiProcessingError(RuntimeError):
    """Raised when a Gemini API call fails after allowed retries."""


T = TypeVar("T")
CHUNK_MAX_CHARS = 12000
CHUNK_OVERLAP_CHARS = 400
MAX_CHUNKS_PROCESSED = 6
REQUEST_TIMEOUT_MS = 60_000
MODEL_CACHE_TTL_SECONDS = 300

FALLBACK_DISPLAY_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.0-flash",
]

# Cache verified model lists by SHA-256 hash of API key (never stores raw key)
_MODEL_CACHE: dict[str, tuple[float, list[str]]] = {}

_STOPWORDS = {
    "about", "above", "after", "again", "against", "among", "because", "before",
    "being", "below", "between", "could", "during", "every", "first", "found",
    "other", "should", "since", "still", "study", "their", "there", "these",
    "those", "through", "under", "using", "where", "which", "while", "would",
}


def _extract_http_code(exc: Exception) -> int | None:
    for attr in ("code", "status_code"):
        val = getattr(exc, attr, None)
        if isinstance(val, int):
            return val
    msg = str(exc)
    for code in (400, 401, 403, 404, 429, 500, 502, 503, 504):
        if re.search(rf"\b{code}\b", msg):
            return code
    return None


def format_gemini_error(exc: Exception, model: str) -> str:
    """Return a clear, safe, human-readable error message without ever leaking API keys."""
    if isinstance(exc, GeminiConfigError):
        return str(exc)

    code = _extract_http_code(exc)
    msg = str(exc)
    lower = msg.lower()

    if code == 400 or "invalid_argument" in lower:
        return f"Gemini rejected the request (HTTP 400) for model '{model}': check input formatting or model parameters."
    if code == 401 or "api key not valid" in lower or "unauthenticated" in lower:
        return "Gemini authentication failed (HTTP 401): GEMINI_API_KEY is invalid or expired."
    if code == 403 or "permission_denied" in lower:
        return f"Gemini permission denied (HTTP 403): your API key does not have access to '{model}'."
    if code == 404 or "not found" in lower:
        return f"Gemini model '{model}' was not found or is unsupported (HTTP 404). Verify available models in Settings."
    if code == 429 or "resource_exhausted" in lower or "rate limit" in lower or "quota" in lower:
        return "Gemini rate limit or quota exceeded (HTTP 429) after bounded retries. Wait briefly and resume failed stages."
    if code in (502, 503) or "unavailable" in lower:
        return "Gemini service is temporarily unavailable (HTTP 503) after retries. Please retry shortly."
    if code == 504 or "timeout" in lower or "timed out" in lower:
        return "Gemini request timed out (HTTP 504). Please retry failed stages."

    return f"Gemini API error ({model}): {msg}"


def _is_transient_error(exc: Exception) -> bool:
    """Identify rate limits, timeouts, and temporary service errors worth retrying."""
    code = _extract_http_code(exc)
    if code in (400, 401, 403, 404):
        return False
    if code in (429, 500, 502, 503, 504):
        return True

    msg = str(exc).lower()
    non_retryable_markers = (
        "api key not valid",
        "invalid_argument",
        "permission_denied",
        "unauthenticated",
        "not found",
    )
    if any(marker in msg for marker in non_retryable_markers):
        return False

    transient_markers = (
        "resource_exhausted",
        "rate limit",
        "quota",
        "unavailable",
        "timeout",
        "timed out",
        "temporarily",
        "connection reset",
    )
    return any(marker in msg for marker in transient_markers)


def _call_with_retry(
    operation: Callable[[], T],
    max_retries: int = 3,
    base_delay: float = 1.5,
) -> T:
    """Execute a Gemini API call with bounded exponential backoff on transient failures."""
    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return operation()
        except GeminiConfigError:
            raise
        except Exception as exc:
            last_exc = exc
            if attempt >= max_retries or not _is_transient_error(exc):
                break
            delay = base_delay * (2**attempt) + random.uniform(0.0, 0.4)
            time.sleep(delay)

    assert last_exc is not None
    raise last_exc


def _create_raw_client() -> tuple[genai.Client, str, str]:
    settings = get_settings()
    if not settings.has_gemini_key:
        raise GeminiConfigError(
            "GEMINI_API_KEY is not configured. Add a valid key in Settings or backend/.env before running AI agents."
        )
    api_key = settings.gemini_api_key.strip()
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
    )
    key_hash = hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16]
    return client, settings.gemini_model.strip(), key_hash


def list_available_gemini_models(force_refresh: bool = False) -> list[str]:
    """Query Google Gemini API for available models supporting generateContent."""
    client, _, key_hash = _create_raw_client()
    now = time.time()
    cached = _MODEL_CACHE.get(key_hash)
    if not force_refresh and cached and (now - cached[0]) < MODEL_CACHE_TTL_SECONDS:
        return cached[1]

    def _fetch() -> list[str]:
        compatible: list[str] = []
        for model_obj in client.models.list():
            name = (getattr(model_obj, "name", "") or "").removeprefix("models/").strip()
            if not name.startswith("gemini-"):
                continue
            # Exclude specialized non-text-generation models
            if any(x in name for x in ("embedding", "imagen", "veo", "tts", "audio", "robotics")):
                continue
            actions = getattr(model_obj, "supported_actions", None)
            if actions is not None and "generateContent" not in actions:
                continue
            compatible.append(name)
        return sorted(set(compatible))

    try:
        models = _call_with_retry(_fetch, max_retries=2)
    except Exception as exc:
        raise GeminiProcessingError(format_gemini_error(exc, "models.list")) from exc

    if not models:
        raise GeminiProcessingError(
            "No generateContent-compatible Gemini models were returned for this API key."
        )
    _MODEL_CACHE[key_hash] = (now, models)
    return models


def verify_and_select_model(client: genai.Client, configured_model: str, key_hash: str) -> str:
    """Verify configured model availability and compatibility before running AI calls."""
    try:
        now = time.time()
        cached = _MODEL_CACHE.get(key_hash)
        if cached and (now - cached[0]) < MODEL_CACHE_TTL_SECONDS:
            available = cached[1]
        else:
            available = list_available_gemini_models(force_refresh=False)
    except GeminiConfigError:
        raise
    except GeminiProcessingError:
        raise
    except Exception as exc:
        raise GeminiProcessingError(format_gemini_error(exc, configured_model or "models.list")) from exc

    if configured_model:
        if configured_model in available:
            return configured_model
        raise GeminiProcessingError(
            f"Configured GEMINI_MODEL '{configured_model}' is not available or incompatible with "
            f"generateContent for your API key. Verified available models include: {', '.join(available[:6])}."
        )

    # Select best available Flash model when no specific model was set
    for preferred in ("gemini-2.5-flash", "gemini-2.0-flash"):
        if preferred in available:
            return preferred
    flash_candidates = [m for m in available if "flash" in m]
    return flash_candidates[0] if flash_candidates else available[0]


def _build_client() -> tuple[genai.Client, str]:
    client, configured_model, key_hash = _create_raw_client()
    verified_model = verify_and_select_model(client, configured_model, key_hash)
    return client, verified_model


def chunk_document_text(
    text: str,
    max_chars: int = CHUNK_MAX_CHARS,
    overlap: int = CHUNK_OVERLAP_CHARS,
) -> list[str]:
    """Split long educational documents on paragraph/section boundaries into bounded chunks."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    paragraphs = re.split(r"\n{2,}", cleaned)
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(para) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            start = 0
            while start < len(para):
                end = min(len(para), start + max_chars)
                chunks.append(para[start:end].strip())
                if end >= len(para):
                    break
                start = max(0, end - overlap)
            continue

        candidate = f"{current}\n\n{para}".strip() if current else para
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current.strip())
            tail = current[-overlap:].strip() if current and overlap > 0 else ""
            current = f"{tail}\n\n{para}".strip() if tail else para

    if current:
        chunks.append(current.strip())

    return chunks[:MAX_CHUNKS_PROCESSED]


def generate_text_with_gemini(system_instruction: str, user_prompt: str) -> str:
    """Run a real text generation call against a verified Google Gemini model."""
    client, model = _build_client()

    def _invoke() -> str:
        response = client.models.generate_content(
            model=model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.3,
            ),
        )
        text = (response.text or "").strip()
        if not text:
            raise GeminiProcessingError("Gemini returned an empty response.")
        return text

    try:
        return _call_with_retry(_invoke)
    except GeminiConfigError:
        raise
    except GeminiProcessingError:
        raise
    except Exception as exc:
        raise GeminiProcessingError(format_gemini_error(exc, model)) from exc


def test_gemini_connection() -> dict:
    """Verify real Google Gemini model availability and text generation with a tiny prompt."""
    settings = get_settings()
    if not settings.has_gemini_key:
        return {
            "ok": False,
            "model": settings.gemini_model,
            "available_models": [],
            "latency_ms": None,
            "response_text": None,
            "error": "GEMINI_API_KEY is not configured in backend/.env.",
        }

    t0 = time.perf_counter()
    try:
        available = list_available_gemini_models(force_refresh=True)
        client, verified_model = _build_client()
        response = _call_with_retry(
            lambda: client.models.generate_content(
                model=verified_model,
                contents="Reply with exactly: ACCESSLEARN_GEMINI_OK",
                config=types.GenerateContentConfig(
                    system_instruction="You are a connectivity probe. Reply concisely.",
                    temperature=0.0,
                ),
            )
        )
        reply = (response.text or "").strip()
        latency_ms = int((time.perf_counter() - t0) * 1000)
        return {
            "ok": bool(reply),
            "model": verified_model,
            "available_models": available[:10],
            "latency_ms": latency_ms,
            "response_text": reply[:120],
            "error": None if reply else "Gemini returned an empty response.",
        }
    except Exception as exc:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        return {
            "ok": False,
            "model": settings.gemini_model,
            "available_models": [],
            "latency_ms": latency_ms,
            "response_text": None,
            "error": format_gemini_error(exc, settings.gemini_model),
        }


def generate_summary(source_text: str, filename: str) -> str:
    """Generate a concise university-level summary using chunked synthesis for long documents."""
    system = (
        "You are the Summary Agent in AccessLearn, a university accessibility platform. "
        "Produce clear, accurate academic summaries grounded strictly in the provided source material. "
        "Do not invent facts or cite external sources not present in the document."
    )
    chunks = chunk_document_text(source_text)
    if not chunks:
        raise GeminiProcessingError("Cannot summarize an empty document.")

    if len(chunks) == 1:
        prompt = (
            f"Create a structured, concise academic summary for '{filename}'.\n\n"
            "Include these Markdown sections:\n"
            "1. **Overview** (2-3 sentences explaining the topic and purpose)\n"
            "2. **Key Concepts & Main Points** (concise bullet list)\n"
            "3. **Important Takeaways for Revision** (3-5 actionable bullets)\n\n"
            f"Source content:\n{chunks[0]}"
        )
        return generate_text_with_gemini(system, prompt)

    chunk_summaries: list[str] = []
    for idx, chunk in enumerate(chunks, start=1):
        chunk_prompt = (
            f"Summarize Part {idx} of {len(chunks)} from '{filename}' in concise bullet points "
            "preserving all key concepts, definitions, and academic findings.\n\n"
            f"Part {idx} content:\n{chunk}"
        )
        chunk_summaries.append(f"### Part {idx}\n" + generate_text_with_gemini(system, chunk_prompt))

    synthesis_prompt = (
        f"Combine these {len(chunks)} section summaries of '{filename}' into one cohesive, non-redundant "
        "academic summary with:\n"
        "1. **Overview**\n"
        "2. **Key Concepts & Main Points**\n"
        "3. **Important Takeaways for Revision**\n\n"
        + "\n\n".join(chunk_summaries)
    )
    return generate_text_with_gemini(system, synthesis_prompt)


def generate_simplified_notes(source_text: str, filename: str) -> str:
    """Generate easy-English learning notes and a terminology glossary across document chunks."""
    system = (
        "You are the Simplification Agent in AccessLearn. "
        "Rewrite complex university material into Easy English (CEFR B1 level) without losing academic accuracy. "
        "Use short sentences, active voice, concrete examples from the text, and explain technical terms."
    )
    chunks = chunk_document_text(source_text)
    if not chunks:
        raise GeminiProcessingError("Cannot simplify an empty document.")

    if len(chunks) == 1:
        prompt = (
            f"Convert '{filename}' into Easy-English study notes.\n\n"
            "Structure your response in Markdown with:\n"
            "1. **Plain-Language Guide** (clear topic headings with short paragraphs and bullet points)\n"
            "2. **Key Terms Explained Simply** (term: plain-English definition based on the text)\n"
            "3. **Quick Self-Check Questions** (3 short questions with brief answers)\n\n"
            f"Source content:\n{chunks[0]}"
        )
        return generate_text_with_gemini(system, prompt)

    part_notes: list[str] = []
    for idx, chunk in enumerate(chunks, start=1):
        part_prompt = (
            f"Rewrite Part {idx} of {len(chunks)} of '{filename}' in Easy English (short sentences, active voice) "
            "and list any technical terms defined in this part.\n\n"
            f"Part {idx} content:\n{chunk}"
        )
        part_notes.append(f"### Part {idx}\n" + generate_text_with_gemini(system, part_prompt))

    merge_prompt = (
        f"Merge these Easy-English section notes for '{filename}' into one clean study guide with:\n"
        "1. **Plain-Language Guide**\n"
        "2. **Key Terms Explained Simply**\n"
        "3. **Quick Self-Check Questions** (3 short questions with brief answers)\n\n"
        + "\n\n".join(part_notes)
    )
    return generate_text_with_gemini(system, merge_prompt)


def generate_dyslexia_and_recommendations(
    source_text: str,
    simplified_notes: str,
    filename: str,
    image_count: int = 0,
) -> tuple[str, list[str]]:
    """Generate dyslexia-friendly formatted content and educator accessibility recommendations."""
    client, model = _build_client()
    first_chunk = (chunk_document_text(source_text, max_chars=9000) or [""])[0]

    prompt = (
        f"Transform '{filename}' (embedded images: {image_count}) into a dyslexia-friendly study edition "
        "and provide 3-4 practical accessibility recommendations for students/instructors.\n\n"
        "Dyslexia-friendly formatting rules:\n"
        "- Short Markdown headings for every micro-topic.\n"
        "- Maximum 2 short sentences per paragraph.\n"
        "- Use bullet points for lists or sequences.\n"
        "- Bold 1-2 anchor keywords per bullet for visual scanning.\n"
        "- Avoid passive voice and dense jargon.\n\n"
        'Return ONLY valid JSON: {"dyslexia_friendly_text": "Markdown content...", '
        '"accessibility_recommendations": ["recommendation 1", "recommendation 2", "recommendation 3"]}\n\n'
        f"Simplified reference:\n{simplified_notes[:10000]}\n\n"
        f"Original source excerpt:\n{first_chunk}"
    )

    def _invoke() -> str:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "You are the Accessibility Agent in AccessLearn specializing in dyslexia-friendly "
                    "educational design and Universal Design for Learning."
                ),
                temperature=0.3,
                response_mime_type="application/json",
            ),
        )
        return (response.text or "").strip()

    try:
        raw = _call_with_retry(_invoke)
        parsed = json.loads(raw)
        dyslexia_text = str(parsed.get("dyslexia_friendly_text", "")).strip()
        raw_recs = parsed.get("accessibility_recommendations", [])
        recs = (
            [str(r).strip() for r in raw_recs if str(r).strip()][:5]
            if isinstance(raw_recs, list)
            else []
        )
        if not dyslexia_text:
            raise GeminiProcessingError("Gemini returned empty dyslexia-friendly content.")
        return dyslexia_text, recs
    except json.JSONDecodeError:
        cleaned = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip() if "raw" in locals() else ""
        if cleaned:
            return cleaned, []
        raise GeminiProcessingError("Failed to parse dyslexia-friendly output from Gemini.")
    except GeminiConfigError:
        raise
    except GeminiProcessingError:
        raise
    except Exception as exc:
        raise GeminiProcessingError(format_gemini_error(exc, model)) from exc


def generate_dyslexia_friendly_text(source_text: str, simplified_notes: str, filename: str) -> str:
    """Backwards-compatible wrapper returning only the dyslexia-friendly text."""
    text, _ = generate_dyslexia_and_recommendations(source_text, simplified_notes, filename)
    return text


def describe_image_with_gemini(image_path: Path, location: str, filename: str) -> tuple[str, str]:
    """Generate accessible alt text and detailed educational description for an extracted image."""
    client, model = _build_client()
    image_bytes = image_path.read_bytes()

    prompt = (
        f"This image was extracted from '{filename}' ({location}). "
        "Generate an accessible description for a blind or low-vision university student.\n"
        "Return ONLY valid JSON with two keys:\n"
        '{"alt_text": "Concise 1-sentence alt text under 150 characters", '
        '"detailed_description": "Clear explanation of all visible text, labels, relationships, trends, or educational meaning."}'
    )

    def _invoke() -> str:
        response = client.models.generate_content(
            model=model,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type="image/png"),
                prompt,
            ],
            config=types.GenerateContentConfig(
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
        return (response.text or "").strip()

    try:
        raw = _call_with_retry(_invoke)
        parsed = json.loads(raw)
        alt_text = str(parsed.get("alt_text", "")).strip()
        detailed = str(parsed.get("detailed_description", "")).strip()
        if not alt_text and not detailed:
            raise GeminiProcessingError("Empty image description returned by Gemini.")
        return alt_text or f"Figure from {location}", detailed or alt_text
    except json.JSONDecodeError:
        cleaned = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip() if "raw" in locals() else ""
        if cleaned:
            return f"Educational figure from {location}", cleaned
        raise GeminiProcessingError("Failed to parse structured image description from Gemini.")
    except GeminiConfigError:
        raise
    except GeminiProcessingError:
        raise
    except Exception as exc:
        raise GeminiProcessingError(format_gemini_error(exc, model)) from exc


def generate_audio_narration_script(summary: str, simplified_notes: str, filename: str) -> str:
    """Create a natural, screen-reader and TTS-friendly spoken narration script."""
    system = (
        "You are the Audio Agent in AccessLearn. Write spoken narration scripts optimized for text-to-speech "
        "and students listening to audio study guides. Do not use Markdown symbols (#, *, `, |), URLs, or visual "
        "references like 'see below'. Use natural transitions and spell out abbreviations on first use."
    )
    prompt = (
        f"Write a clear spoken audio study script (350 to 650 words) for '{filename}' based on the summary "
        "and simplified notes below. Start with a friendly introduction stating the document title, then cover the "
        "main ideas in logical order, and end with a short recap.\n\n"
        f"Summary:\n{summary[:8000]}\n\n"
        f"Simplified Notes:\n{simplified_notes[:8000]}"
    )
    return generate_text_with_gemini(system, prompt)


def _content_keywords(text: str) -> set[str]:
    words = re.findall(r"[a-z]{5,}", (text or "").lower())
    return {w for w in words if w not in _STOPWORDS}


def verify_accessibility_outputs(
    source_text: str,
    summary: str,
    simplified_notes: str,
    dyslexia_text: str,
    image_count: int,
    described_images: int,
    audio_ready: bool,
) -> VerificationReport:
    """Combine completeness, source-alignment, and Gemini consistency checks."""
    src_kw = _content_keywords(source_text)
    gen_kw = _content_keywords(f"{summary} {simplified_notes}")
    overlap_count = len(src_kw & gen_kw) if src_kw else 0
    related_to_source = (len(src_kw) < 5) or (overlap_count >= min(3, len(src_kw)))

    checks: list[VerificationCheck] = [
        VerificationCheck(
            name="Source text extraction",
            passed=len(source_text.strip()) >= 20,
            message=f"Extracted {len(source_text.split())} words from document."
            if source_text.strip()
            else "No text extracted.",
        ),
        VerificationCheck(
            name="Academic summary completeness",
            passed=len(summary.strip()) >= 80,
            message=f"Summary contains {len(summary.split())} words."
            if summary.strip()
            else "Summary is empty.",
        ),
        VerificationCheck(
            name="Easy-English simplification",
            passed=len(simplified_notes.strip()) >= 100,
            message=f"Simplified notes contain {len(simplified_notes.split())} words."
            if simplified_notes.strip()
            else "Simplified notes are empty.",
        ),
        VerificationCheck(
            name="Source content relevance",
            passed=related_to_source,
            message=(
                f"Verified {overlap_count} shared key domain terms between source and generated notes."
                if related_to_source
                else "Generated summary/notes show insufficient keyword alignment with source material."
            ),
        ),
        VerificationCheck(
            name="Dyslexia-friendly adaptation",
            passed=len(dyslexia_text.strip()) >= 80,
            message="Chunked, scannable dyslexia-friendly text generated."
            if dyslexia_text.strip()
            else "Dyslexia-friendly text is empty.",
        ),
        VerificationCheck(
            name="Image accessibility descriptions",
            passed=(image_count == 0) or (described_images == image_count),
            message=(
                "No embedded images detected in this document."
                if image_count == 0
                else f"Described {described_images} of {image_count} extracted image(s)."
            ),
        ),
        VerificationCheck(
            name="Accessible audio output",
            passed=audio_ready,
            message="Playable and downloadable audio file generated."
            if audio_ready
            else "Audio narration file could not be generated.",
        ),
    ]

    passed_count = sum(1 for c in checks if c.passed)
    deterministic_score = round((passed_count / len(checks)) * 100)

    recommendations: list[str] = []
    gemini_summary = ""
    try:
        client, model = _build_client()
        audit_prompt = (
            "Review these generated accessible learning outputs against the source excerpt for factual accuracy, "
            "consistency across formats, and accessibility.\n"
            'Return ONLY valid JSON: {"summary": "2-sentence quality assessment", '
            '"recommendations": ["short actionable tip 1", "short actionable tip 2"]}\n\n'
            f"Source excerpt:\n{source_text[:6000]}\n\n"
            f"Summary:\n{summary[:3000]}\n\n"
            f"Simplified Notes:\n{simplified_notes[:3000]}\n\n"
            f"Dyslexia Edition:\n{dyslexia_text[:3000]}"
        )

        def _invoke_audit() -> str:
            response = client.models.generate_content(
                model=model,
                contents=audit_prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )
            return (response.text or "").strip()

        raw = _call_with_retry(_invoke_audit, max_retries=2)
        parsed = json.loads(raw)
        gemini_summary = str(parsed.get("summary", "")).strip()
        raw_recs = parsed.get("recommendations", [])
        if isinstance(raw_recs, list):
            recommendations = [str(r).strip() for r in raw_recs if str(r).strip()][:4]
    except Exception:
        gemini_summary = (
            f"Automated verification completed {passed_count}/{len(checks)} accessibility checks."
        )

    if passed_count == len(checks):
        overall_status = "passed"
    elif passed_count >= 5:
        overall_status = "warnings"
    else:
        overall_status = "incomplete"

    return VerificationReport(
        overall_status=overall_status,
        score=deterministic_score,
        checks=checks,
        recommendations=recommendations,
        summary=gemini_summary or f"Completed {passed_count} of {len(checks)} accessibility checks.",
    )

def generate_image_chat_with_gemini(
    image_bytes: bytes,
    mime_type: str,
    system_instruction: str,
    user_prompt: str,
) -> str:
    """Answer a chat question using an uploaded image."""
    client, model = _build_client()

    def _invoke() -> str:
        response = client.models.generate_content(
            model=model,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                user_prompt,
            ],
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.3,
            ),
        )
        result = (response.text or "").strip()
        if not result:
            raise GeminiProcessingError("Gemini returned an empty image response.")
        return result

    try:
        return _call_with_retry(_invoke)
    except GeminiConfigError:
        raise
    except GeminiProcessingError:
        raise
    except Exception as exc:
        raise GeminiProcessingError(format_gemini_error(exc, model)) from exc
