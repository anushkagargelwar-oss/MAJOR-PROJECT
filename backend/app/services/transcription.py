from __future__ import annotations

import tempfile
from pathlib import Path

try:
    import whisper  # type: ignore
except Exception:  # pragma: no cover
    whisper = None

from app.core.config import settings


class WhisperTranscriber:
    def __init__(self) -> None:
        self._model = None

    def transcribe_file(self, audio_path: Path) -> dict:
        if whisper is None:
            raise RuntimeError(
                "Transcription dependency not installed. Install with: pip install openai-whisper"
            )
        if self._model is None:
            self._model = whisper.load_model(settings.whisper_model)
        return self._model.transcribe(str(audio_path))

    def transcribe_bytes(self, audio_bytes: bytes, suffix: str = ".mp3") -> str:
        if whisper is None:
            raise RuntimeError(
                "Transcription dependency not installed. Install with: pip install openai-whisper"
            )
        if self._model is None:
            self._model = whisper.load_model(settings.whisper_model)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / f"audio{suffix}"
            p.write_bytes(audio_bytes)
            result = self._model.transcribe(str(p))
            return (result.get("text") or "").strip()


transcriber = WhisperTranscriber()

