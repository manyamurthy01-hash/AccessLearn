"""Configuration and environment settings for AccessLearn backend."""

from pathlib import Path
from urllib.parse import urlparse
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
UPLOADS_DIR = STORAGE_DIR / "uploads"
AUDIO_DIR = STORAGE_DIR / "audio"
IMAGES_DIR = STORAGE_DIR / "images"
OUTPUTS_DIR = STORAGE_DIR / "outputs"
CHAT_UPLOADS_DIR = STORAGE_DIR / "chat_uploads"
CHAT_AUDIO_DIR = STORAGE_DIR / "chat_audio"
JOBS_DIR = STORAGE_DIR / "jobs"

for _dir in (
    STORAGE_DIR,
    UPLOADS_DIR,
    AUDIO_DIR,
    IMAGES_DIR,
    OUTPUTS_DIR,
    CHAT_UPLOADS_DIR,
    CHAT_AUDIO_DIR,
    JOBS_DIR,
):
    _dir.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    """Application settings loaded from backend/.env and process environment."""

    database_url: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def has_gemini_key(self) -> bool:
        key = (self.gemini_api_key or "").strip()
        return bool(key) and not key.startswith("your_")

    @property
    def has_database_url(self) -> bool:
        url = (self.database_url or "").strip()
        return bool(url) and "YOUR_POSTGRES_PASSWORD" not in url

    @property
    def database_url_preview(self) -> str:
        """Return a safe non-secret host/port/db preview without credentials."""
        url = (self.database_url or "").strip()
        if not url:
            return "Not configured"
        try:
            parsed = urlparse(url)
            host = parsed.hostname or "localhost"
            port = parsed.port or 5432
            db = (parsed.path or "").lstrip("/") or "postgres"
            return f"{host}:{port}/{db}"
        except Exception:
            return "Configured"


def get_settings() -> Settings:
    """Return fresh Settings so runtime .env updates take effect cleanly."""
    return Settings()
