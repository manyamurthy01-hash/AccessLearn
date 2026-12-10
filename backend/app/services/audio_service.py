"""Accessible audio synthesis service with online gTTS and offline Windows SAPI5 fallback."""

from pathlib import Path
from typing import Optional

from gtts import gTTS

from ..config import AUDIO_DIR


MAX_AUDIO_CHARS = 5000


def synthesize_audio(job_id: str, script_text: str) -> tuple[Optional[str], Optional[str], str, Optional[str]]:
    """
    Generate an accessible audio file from the narration script.

    Returns (audio_url, audio_filename, audio_status, audio_error).
    """
    cleaned = " ".join((script_text or "").split()).strip()
    if not cleaned:
        return None, None, "error", "Narration script is empty; audio cannot be generated."

    excerpt = cleaned[:MAX_AUDIO_CHARS]
    mp3_filename = f"{job_id}.mp3"
    mp3_path = AUDIO_DIR / mp3_filename

    # Primary: gTTS (produces crisp MP3 compatible with all browsers)
    gtts_error: Optional[str] = None
    try:
        tts = gTTS(text=excerpt, lang="en", slow=False)
        tts.save(str(mp3_path))
        if mp3_path.exists() and mp3_path.stat().st_size > 0:
            return f"/api/jobs/{job_id}/audio", mp3_filename, "ready", None
        gtts_error = "gTTS produced an empty audio file."
    except Exception as exc:
        gtts_error = str(exc)

    # Fallback: Offline pyttsx3 (Windows SAPI5 WAV)
    wav_filename = f"{job_id}.wav"
    wav_path = AUDIO_DIR / wav_filename
    try:
        import pyttsx3

        try:
            import pythoncom
            pythoncom.CoInitialize()
            com_initialized = True
        except Exception:
            com_initialized = False

        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", 165)
            engine.save_to_file(excerpt, str(wav_path))
            engine.runAndWait()
            engine.stop()
        finally:
            if com_initialized:
                pythoncom.CoUninitialize()

        if wav_path.exists() and wav_path.stat().st_size > 0:
            return f"/api/jobs/{job_id}/audio", wav_filename, "ready", None
    except Exception as fallback_exc:
        return (
            None,
            None,
            "error",
            f"Audio synthesis failed. gTTS error: {gtts_error}; offline TTS error: {fallback_exc}",
        )

    return None, None, "error", f"Audio synthesis failed: {gtts_error or 'Unknown error'}"
