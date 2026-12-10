"""Pydantic schemas for AccessLearn jobs, seven-agent states, and API payloads."""

from datetime import datetime, timezone
from typing import Literal, Optional
from pydantic import BaseModel, Field


AgentStatusValue = Literal["idle", "queued", "running", "completed", "failed", "skipped"]
JobStatusValue = Literal["uploaded", "processing", "completed", "failed"]


AGENT_DEFINITIONS: list[dict[str, str]] = [
    {
        "id": "supervisor",
        "name": "Supervisor Agent",
        "role": "Coordinates the multi-agent workflow, validates inputs, and aggregates outputs.",
    },
    {
        "id": "document_reader",
        "name": "Document Reader Agent",
        "role": "Extracts text, structure, and embedded images from PDF, PPTX, and DOCX files.",
    },
    {
        "id": "summary",
        "name": "Summary Agent",
        "role": "Creates concise university-level summaries and key takeaways using Gemini.",
    },
    {
        "id": "simplification",
        "name": "Simplification Agent",
        "role": "Converts complex academic content into easy-English notes and key-term glossaries.",
    },
    {
        "id": "accessibility",
        "name": "Accessibility Agent",
        "role": "Prepares dyslexia-friendly text layouts and multimodal image descriptions.",
    },
    {
        "id": "audio",
        "name": "Audio Agent",
        "role": "Generates an accessible narration script and synthesizes downloadable audio output.",
    },
    {
        "id": "verification",
        "name": "Verification Agent",
        "role": "Checks generated outputs for completeness, readability, and accessibility quality.",
    },
]


def utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


class AgentState(BaseModel):
    """Live execution state of one of the seven cooperating agents."""

    id: str
    name: str
    role: str
    status: AgentStatusValue = "idle"
    detail: str = "Waiting to start"
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    duration_ms: Optional[int] = None
    error: Optional[str] = None


class ImageDescriptionItem(BaseModel):
    """Extracted image metadata paired with Gemini-generated alt text and description."""

    image_id: str
    filename: str
    location: str
    url: str
    alt_text: str = ""
    detailed_description: str = ""
    status: Literal["pending", "described", "error", "skipped"] = "pending"
    error: Optional[str] = None


class VerificationCheck(BaseModel):
    """Single automated quality or accessibility check."""

    name: str
    passed: bool
    message: str


class VerificationReport(BaseModel):
    """Completeness and quality report produced by Verification Agent."""

    overall_status: Literal["passed", "warnings", "incomplete"] = "incomplete"
    score: int = 0
    checks: list[VerificationCheck] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    summary: str = ""
    approval_status: Literal["pending", "approved", "needs_revision"] = "pending"
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None


class DocumentStats(BaseModel):
    """Metadata extracted from the source learning material."""

    pages_or_slides: int = 0
    unit_label: str = "sections"
    word_count: int = 0
    char_count: int = 0
    image_count: int = 0


class ConversionResults(BaseModel):
    """All accessible outputs produced for a learning material."""

    extracted_text: str = ""
    summary: str = ""
    simplified_notes: str = ""
    dyslexia_friendly_text: str = ""
    image_descriptions: list[ImageDescriptionItem] = Field(default_factory=list)
    accessibility_recommendations: list[str] = Field(default_factory=list)
    audio_script: str = ""
    audio_url: Optional[str] = None
    audio_filename: Optional[str] = None
    audio_status: Literal["not_started", "ready", "error"] = "not_started"
    audio_error: Optional[str] = None
    output_dir: Optional[str] = None
    verification: Optional[VerificationReport] = None
    edited_at: Optional[str] = None


class LogEntry(BaseModel):
    """Timestamped workflow log message."""

    timestamp: str
    agent: str
    level: Literal["info", "warning", "error"] = "info"
    message: str


class JobRecord(BaseModel):
    """Full persisted record of an uploaded file and its conversion workflow."""

    id: str
    user_id: str = "default-university-user"
    filename: str
    file_type: str
    file_size_bytes: int
    uploaded_at: str
    status: JobStatusValue = "uploaded"
    current_stage: str = "Uploaded – ready to process"
    error: Optional[str] = None
    document_stats: DocumentStats = Field(default_factory=DocumentStats)
    agents: list[AgentState] = Field(default_factory=list)
    results: ConversionResults = Field(default_factory=ConversionResults)
    logs: list[LogEntry] = Field(default_factory=list)


class UpdateResultsRequest(BaseModel):
    """Editable fields that a user can review and save on the Results page."""

    summary: Optional[str] = None
    simplified_notes: Optional[str] = None
    dyslexia_friendly_text: Optional[str] = None
    audio_script: Optional[str] = None
    image_descriptions: Optional[list[ImageDescriptionItem]] = None


class ApprovalUpdateRequest(BaseModel):
    """Payload to approve or request revisions on a verification report."""

    approval_status: Literal["pending", "approved", "needs_revision"]
    approved_by: Optional[str] = "University Reviewer"


class SettingsUpdateRequest(BaseModel):
    """Backend configuration updates stored locally in backend/.env (never exposed to browser JS)."""

    gemini_model: Optional[str] = None
    gemini_api_key: Optional[str] = None


def build_initial_agents() -> list[AgentState]:
    """Create the initial idle state list for all seven agents."""
    return [
        AgentState(id=item["id"], name=item["name"], role=item["role"])
        for item in AGENT_DEFINITIONS
    ]
