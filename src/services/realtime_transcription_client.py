"""Realtime transcription client abstractions."""

from __future__ import annotations

import base64
import queue
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Iterable, Iterator, Literal, Optional

import numpy as np

from lib.config import AssistantConfig
from lib.exceptions import ConfigurationError, RealtimeSessionError
from lib.logger import get_logger

logger = get_logger(__name__)

try:
    import dashscope
    from dashscope.audio.qwen_omni import MultiModality, OmniRealtimeCallback
    from dashscope.audio.qwen_omni import OmniRealtimeConversation
    from dashscope.audio.qwen_omni.omni_realtime import TranscriptionParams
except ImportError:  # pragma: no cover - exercised in environments without SDK
    dashscope = None
    MultiModality = None
    OmniRealtimeCallback = object
    OmniRealtimeConversation = None
    TranscriptionParams = None


@dataclass
class RealtimeTranscriptEvent:
    """A transcript update emitted by the realtime service."""

    text: str
    event_type: Literal[
        "speech_started",
        "speech_stopped",
        "partial_transcript",
        "final_transcript",
    ] = "final_transcript"
    is_final: bool = True
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=datetime.now)
    source: str = "realtime"
    latency_ms: Optional[int] = None
    metadata: dict = field(default_factory=dict)

    @classmethod
    def speech_started(cls, *, source: str = "realtime", metadata: Optional[dict] = None):
        return cls(
            event_type="speech_started",
            text="",
            is_final=False,
            source=source,
            metadata=metadata or {},
        )

    @classmethod
    def speech_stopped(cls, *, source: str = "realtime", metadata: Optional[dict] = None):
        return cls(
            event_type="speech_stopped",
            text="",
            is_final=False,
            source=source,
            metadata=metadata or {},
        )

    @classmethod
    def partial_transcript(
        cls,
        text: str,
        *,
        source: str = "realtime",
        metadata: Optional[dict] = None,
    ):
        return cls(
            event_type="partial_transcript",
            text=text,
            is_final=False,
            source=source,
            metadata=metadata or {},
        )

    @classmethod
    def final_transcript(
        cls,
        text: str,
        *,
        source: str = "realtime",
        metadata: Optional[dict] = None,
    ):
        return cls(
            event_type="final_transcript",
            text=text,
            is_final=True,
            source=source,
            metadata=metadata or {},
        )


class PlaceholderRealtimeTranscriptionClient:
    """Fail-fast placeholder until a concrete cloud provider is wired in."""

    def __init__(self, config: AssistantConfig):
        self.config = config

    def start_session(self) -> None:
        logger.info("Realtime transcription provider is placeholder")

    def stream_transcripts(
        self,
        audio_chunks: Iterable[np.ndarray],
        *,
        sample_rate: int,
        channels: int,
    ) -> Iterator[RealtimeTranscriptEvent]:
        del audio_chunks, sample_rate, channels
        raise ConfigurationError(
            "REALTIME_PROVIDER=placeholder. Configure a cloud realtime "
            "transcription provider or run with --mock for local verification."
        )

    def close(self) -> None:
        logger.info("Placeholder realtime transcription client closed")


class MockRealtimeTranscriptionClient:
    """Deterministic mock realtime client for tests and local dry runs."""

    def __init__(self, scripted_transcripts: Optional[list[str]] = None):
        self.scripted_transcripts = scripted_transcripts or [
            "这是一个模拟的实时转录结果。"
        ]
        self._started = False

    def start_session(self) -> None:
        self._started = True
        logger.info("Mock realtime transcription session started")

    def stream_transcripts(
        self,
        audio_chunks: Iterable[np.ndarray],
        *,
        sample_rate: int,
        channels: int,
    ) -> Iterator[RealtimeTranscriptEvent]:
        del sample_rate, channels
        if not self._started:
            raise RuntimeError("Mock realtime session has not been started")

        chunks_seen = 0
        for chunk in audio_chunks:
            if chunk.size == 0:
                continue
            chunks_seen += 1
            if chunks_seen > len(self.scripted_transcripts):
                break
            yield RealtimeTranscriptEvent.final_transcript(
                self.scripted_transcripts[chunks_seen - 1],
                source="mock-realtime",
            )

    def close(self) -> None:
        logger.info("Mock realtime transcription client closed")


class _DashScopeCallback(OmniRealtimeCallback):
    """Callback adapter that turns DashScope events into queue entries."""

    def __init__(self, event_queue: queue.Queue, error_queue: queue.Queue):
        self._event_queue = event_queue
        self._error_queue = error_queue

    def on_open(self) -> None:
        logger.info("DashScope realtime connection opened")

    def on_close(self, close_status_code, close_msg) -> None:
        logger.info(
            "DashScope realtime connection closed (code=%s, msg=%s)",
            close_status_code,
            close_msg,
        )

    def on_event(self, response) -> None:
        try:
            event_type = response.get("type")
            if event_type == "session.created":
                logger.info(
                    "DashScope realtime session created: %s",
                    response.get("session", {}).get("id"),
                )
                return

            if event_type == "conversation.item.input_audio_transcription.completed":
                transcript = response.get("transcript", "").strip()
                if transcript:
                    self._event_queue.put(
                        RealtimeTranscriptEvent.final_transcript(
                            transcript,
                            source="dashscope-realtime",
                            metadata={"raw_event_type": event_type},
                        )
                    )
                return

            if event_type == "conversation.item.input_audio_transcription.text":
                text_only = response.get("text", "").strip()
                stash = response.get("stash", "").strip()
                partial_text = (text_only + stash).strip()
                logger.debug("DashScope partial transcript: %s", partial_text)
                if text_only:
                    self._event_queue.put(
                        RealtimeTranscriptEvent.partial_transcript(
                            text_only,
                            source="dashscope-realtime",
                            metadata={"raw_event_type": event_type, "full_text": partial_text},
                        )
                    )
                return

            if event_type == "input_audio_buffer.speech_started":
                logger.info("DashScope speech started")
                self._event_queue.put(
                    RealtimeTranscriptEvent.speech_started(
                        source="dashscope-realtime",
                        metadata={"raw_event_type": event_type},
                    )
                )
                return

            if event_type == "input_audio_buffer.speech_stopped":
                logger.info("DashScope speech stopped")
                self._event_queue.put(
                    RealtimeTranscriptEvent.speech_stopped(
                        source="dashscope-realtime",
                        metadata={"raw_event_type": event_type},
                    )
                )
                return

            logger.debug("Ignoring DashScope realtime event type: %s", event_type)
        except Exception as exc:  # pragma: no cover - defensive path
            self._error_queue.put(
                RealtimeSessionError(f"Failed to process DashScope callback event: {exc}")
            )


class DashScopeRealtimeTranscriptionClient:
    """Realtime transcription client backed by DashScope Qwen Omni."""

    def __init__(
        self,
        config: AssistantConfig,
        *,
        conversation_factory: Optional[Callable[..., object]] = None,
    ):
        self.config = config
        self._conversation_factory = conversation_factory or OmniRealtimeConversation
        self._event_queue: queue.Queue[RealtimeTranscriptEvent] = queue.Queue()
        self._error_queue: queue.Queue[Exception] = queue.Queue()
        self._callback = _DashScopeCallback(self._event_queue, self._error_queue)
        self._conversation = None
        self._started = False
        self._closed = False
        self._lock = threading.Lock()

    def start_session(self) -> None:
        if self._started:
            return

        if dashscope is None or OmniRealtimeConversation is None or TranscriptionParams is None:
            raise ConfigurationError(
                "dashscope is not installed. Run `python -m pip install -U dashscope`."
            )

        dashscope.api_key = self.config.realtime_api_key
        self._conversation = self._conversation_factory(
            model=self.config.realtime_model,
            url=self.config.realtime_api_base,
            callback=self._callback,
            api_key=self.config.realtime_api_key,
        )

        try:
            self._conversation.connect()
            self._conversation.update_session(
                output_modalities=[MultiModality.TEXT],
                enable_input_audio_transcription=True,
                turn_detection_threshold=getattr(
                    self.config, "realtime_turn_detection_threshold", 0.5
                ),
                transcription_params=TranscriptionParams(
                    language=self.config.realtime_language,
                    sample_rate=self.config.audio_sample_rate,
                    input_audio_format="pcm",
                ),
            )
        except Exception as exc:
            self.close()
            raise RealtimeSessionError(
                f"Failed to start DashScope realtime session: {exc}"
            ) from exc

        self._started = True
        self._closed = False

    def stream_transcripts(
        self,
        audio_chunks: Iterable[np.ndarray],
        *,
        sample_rate: int,
        channels: int,
    ) -> Iterator[RealtimeTranscriptEvent]:
        if not self._started or self._conversation is None:
            raise RuntimeError("DashScope realtime session has not been started")

        logger.info(
            "Streaming audio to DashScope realtime ASR (sample_rate=%s, channels=%s)",
            sample_rate,
            channels,
        )

        for chunk in audio_chunks:
            self._raise_callback_error_if_any()

            if self._closed:
                break

            if chunk.size == 0:
                continue

            pcm_chunk = np.asarray(chunk, dtype=np.int16).tobytes()
            audio_b64 = base64.b64encode(pcm_chunk).decode("ascii")

            try:
                self._conversation.append_audio(audio_b64)
            except Exception as exc:
                raise RealtimeSessionError(
                    f"Failed to send audio to DashScope realtime session: {exc}"
                ) from exc

            yield from self._drain_events()

        self._raise_callback_error_if_any()
        yield from self._drain_events()

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True

            if self._conversation is not None:
                try:
                    if self._started:
                        self._conversation.end_session(timeout=self.config.realtime_read_timeout)
                except Exception as exc:
                    logger.warning("DashScope end_session failed during close: %s", exc)
                finally:
                    try:
                        self._conversation.close()
                    except Exception as exc:
                        logger.warning("DashScope connection close failed: %s", exc)

            self._started = False
            logger.info("DashScope realtime transcription client closed")

    def _drain_events(self) -> Iterator[RealtimeTranscriptEvent]:
        while True:
            try:
                yield self._event_queue.get_nowait()
            except queue.Empty:
                break

    def _raise_callback_error_if_any(self) -> None:
        try:
            exc = self._error_queue.get_nowait()
        except queue.Empty:
            return
        raise exc
