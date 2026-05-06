"""Whisper API-based speech recognition.

Uses OpenAI Whisper API or compatible services for better accuracy.
"""

import time
from pathlib import Path
from datetime import datetime
from openai import OpenAI

from lib.exceptions import RecognitionError
from lib.data_models import TranscriptionResult
from lib.logger import get_logger

logger = get_logger(__name__)


class WhisperAPIRecognizer:
    """Speech recognizer using Whisper API."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "whisper-1",
        language: str = "zh",
    ):
        """Initialize Whisper API recognizer.

        Args:
            api_key: API key
            base_url: API base URL (default OpenAI)
            model: Model name (default whisper-1)
            language: Language code (default zh for Chinese)
        """
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.language = language
        logger.info("Whisper API recognizer initialized")

    def transcribe(self, audio_path: str, audio_id: str = None) -> TranscriptionResult:
        """Transcribe audio file using Whisper API.

        Args:
            audio_path: Path to audio file
            audio_id: Optional audio ID for tracking

        Returns:
            TranscriptionResult with transcribed text

        Raises:
            FileNotFoundError: If audio file doesn't exist
            RecognitionError: If transcription fails
        """
        audio_file = Path(audio_path)
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        logger.info(f"Starting API transcription: {audio_file.name}")
        start_time = time.time()

        try:
            with open(audio_file, "rb") as f:
                response = self.client.audio.transcriptions.create(
                    model=self.model,
                    file=f,
                    language=self.language,
                    response_format="text",
                )

            processing_time = time.time() - start_time
            transcribed_text = response.strip()

            if not transcribed_text:
                logger.warning("API transcription returned empty text")

            result = TranscriptionResult(
                audio_id=audio_id or audio_file.stem,
                text=transcribed_text,
                language=self.language,
                confidence=None,  # API doesn't provide confidence
                processing_time=processing_time,
                timestamp=datetime.now(),
                recognizer="whisper-api",
            )

            logger.info(
                f"API transcription complete: {len(transcribed_text)} chars, "
                f"{processing_time:.2f}s"
            )

            return result

        except Exception as e:
            logger.error(f"Whisper API failed: {e}")
            raise RecognitionError(f"API transcription failed: {e}")

    def close(self):
        """Close recognizer (cleanup)."""
        logger.info("Whisper API recognizer closed")
