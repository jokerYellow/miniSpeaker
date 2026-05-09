"""DashScope TTS engine implementation."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime
from typing import Optional

import sounddevice as sd

logger = logging.getLogger(__name__)


@dataclass
class TTSRequest:
    """TTS conversion request."""
    text: str
    voice: str = "longanhuan"
    speed: float = 1.0
    volume: float = 0.8
    format: str = "mp3"
    priority: int = 0

    def __post_init__(self):
        if not self.text or not self.text.strip():
            raise ValueError("Text cannot be empty")
        if not 0.5 <= self.speed <= 2.0:
            raise ValueError(f"Speed must be in [0.5, 2.0], got {self.speed}")
        if not 0.0 <= self.volume <= 1.0:
            raise ValueError(f"Volume must be in [0.0, 1.0], got {self.volume}")
        if self.format not in ["mp3", "wav", "ogg"]:
            raise ValueError(f"Unsupported format: {self.format}")


@dataclass
class AudioData:
    """Generated audio data."""
    file_path: Path
    duration: float
    format: str
    sample_rate: int
    channels: int
    source_text: str
    created_at: datetime
    bitrate: Optional[int] = None


class TTSConversionError(Exception):
    """Raised when TTS conversion fails."""


class NetworkError(Exception):
    """Raised when network is required but unavailable."""

try:
    import dashscope
    from dashscope.audio.tts_v2 import AudioFormat, ResultCallback, SpeechSynthesizer
except ImportError:  # pragma: no cover
    dashscope = None
    AudioFormat = None
    ResultCallback = object
    SpeechSynthesizer = None


class _SoundDeviceCallback(ResultCallback):
    """Play PCM bytes through sounddevice."""

    def __init__(self, output_device: Optional[str] = None):
        self.output_device = output_device
        self.stream = None
        self.error_message: Optional[str] = None
        self._closed = False

    def on_open(self) -> None:
        self.stream = sd.RawOutputStream(
            samplerate=22050,
            channels=1,
            dtype="int16",
            device=self.output_device,
        )
        self.stream.start()
        self._closed = False
        logger.info("DashScope TTS websocket opened")

    def on_complete(self) -> None:
        logger.info("DashScope TTS streaming complete")

    def on_error(self, message) -> None:
        self.error_message = str(message)
        logger.error("DashScope TTS streaming failed: %s", message)

    def on_close(self) -> None:
        self._closed = True
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        logger.info("DashScope TTS websocket closed")

    def on_event(self, message: str) -> None:
        logger.debug("DashScope TTS event: %s", message)

    def on_data(self, data: bytes) -> None:
        if self._closed or self.stream is None:
            return
        try:
            self.stream.write(data)
        except Exception as exc:
            self.error_message = str(exc)
            self._closed = True
            logger.warning("DashScope TTS output write ignored after stream close: %s", exc)

    def abort(self) -> None:
        self.on_close()


class DashScopeTTSEngine:
    """TTS engine using DashScope CosyVoice."""

    def __init__(self, config=None, output_sink=None):
        self.config = config
        self._streaming_callback: Optional[_SoundDeviceCallback] = None
        self._streaming_synthesizer = None
        self._pending_text = ""
        logger.info("DashScopeTTSEngine initialized")

    async def convert(self, request: TTSRequest) -> AudioData:
        """Convert text to a local MP3 file."""
        synthesizer = self._build_synthesizer(
            voice=request.voice,
            speech_rate=request.speed,
            volume=request.volume,
            audio_format=AudioFormat.MP3_22050HZ_MONO_256KBPS,
        )

        output_path = self._generate_output_path(request.text, request.voice)
        try:
            audio = synthesizer.call(request.text)
            if not audio:
                raise TTSConversionError("DashScope TTS returned empty audio")
            output_path.write_bytes(audio)
            return AudioData(
                file_path=output_path,
                duration=0.0,
                format="mp3",
                sample_rate=22050,
                channels=1,
                source_text=request.text,
                created_at=datetime.now(),
            )
        except Exception as exc:
            logger.error("DashScope TTS conversion failed: %s", exc)
            raise TTSConversionError(f"Conversion failed: {exc}") from exc

    def supports_live_streaming(self) -> bool:
        return True

    def start_live_stream(self, voice: str, speed: float, volume: float) -> None:
        self._pending_text = ""
        self._streaming_callback = _SoundDeviceCallback(
            output_device=getattr(self.config, "audio_output_device", None),
        )
        self._streaming_synthesizer = self._build_synthesizer(
            voice=voice,
            speech_rate=speed,
            volume=volume,
            audio_format=AudioFormat.PCM_22050HZ_MONO_16BIT,
            callback=self._streaming_callback,
        )

    def stream_text_chunk(self, text: str) -> None:
        if not text or not text.strip():
            return
        if self._streaming_synthesizer is None:
            raise TTSConversionError("DashScope live stream has not been started")
        self._pending_text += text
        if self._should_flush_pending(final=False):
            self._flush_pending_text()

    def finish_live_stream(self) -> None:
        if self._streaming_synthesizer is None:
            return
        try:
            self._flush_pending_text(final=True)
            self._streaming_synthesizer.streaming_complete()
            if self._streaming_callback and self._streaming_callback.error_message:
                raise TTSConversionError(self._streaming_callback.error_message)
        except Exception as exc:
            if isinstance(exc, TTSConversionError):
                raise
            raise TTSConversionError(f"Streaming failed: {exc}") from exc
        finally:
            self._streaming_synthesizer = None
            self._streaming_callback = None
            self._pending_text = ""

    def stop_live_stream(self) -> None:
        synthesizer = self._streaming_synthesizer
        callback = self._streaming_callback
        self._streaming_synthesizer = None
        self._streaming_callback = None
        self._pending_text = ""
        if synthesizer is not None:
            cancel_stream = getattr(synthesizer, "streaming_cancel", None)
            if callable(cancel_stream):
                try:
                    cancel_stream()
                except Exception as exc:
                    logger.warning("Failed to cancel DashScope live stream cleanly: %s", exc)
        if callback is not None:
            try:
                callback.abort()
            except Exception as exc:
                logger.warning("Failed to stop DashScope live stream cleanly: %s", exc)

    def get_name(self) -> str:
        return "dashscope"

    def _build_synthesizer(
        self,
        *,
        voice: str,
        speech_rate: float,
        volume: float,
        audio_format,
        callback: Optional[ResultCallback] = None,
    ):
        if dashscope is None or SpeechSynthesizer is None or AudioFormat is None:
            raise TTSConversionError(
                "dashscope is not installed. Run `python -m pip install -U dashscope`."
            )

        api_key = getattr(self.config, "dashscope_api_key", None)
        if not api_key:
            raise NetworkError("DASHSCOPE_API_KEY or REALTIME_API_KEY is required for DashScope TTS")

        dashscope.api_key = api_key
        dashscope.base_websocket_api_url = self.config.dashscope_tts_base_url

        return SpeechSynthesizer(
            model=self.config.dashscope_tts_model,
            voice=voice,
            format=audio_format,
            volume=max(0, min(100, int(volume * 100))),
            speech_rate=speech_rate,
            callback=callback,
            url=self.config.dashscope_tts_base_url,
        )

    def _generate_output_path(self, text: str, voice: str) -> Path:
        import hashlib

        hash_input = f"{text}:{voice}".encode()
        hash_hex = hashlib.md5(hash_input).hexdigest()[:16]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"tts_{timestamp}_{hash_hex}.mp3"
        output_dir = Path("/tmp/tts_cache")
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir / filename

    def _should_flush_pending(self, *, final: bool) -> bool:
        normalized = self._pending_text.strip()
        if not normalized:
            return False
        if re.search(r"[。！？；!?;\n]$", normalized):
            return True
        if final:
            return len(normalized) >= 2
        return len(normalized) >= 6

    def _flush_pending_text(self, *, final: bool = False) -> None:
        if not self._streaming_synthesizer:
            return
        if not self._should_flush_pending(final=final):
            return

        text = self._pending_text.strip()
        if not text:
            return

        self._streaming_synthesizer.streaming_call(text)
        self._pending_text = ""
