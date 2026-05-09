"""Single-entry realtime voice session orchestration."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from enum import Enum
import queue
import re
import sys
import threading
from typing import Optional

import numpy as np

from lib.config import AssistantConfig
from lib.exceptions import AudioDeviceError, ConfigurationError, LLMError
from lib.logger import get_logger, setup_logger
from lib.display import (
    print_header,
    print_status,
    show_error,
    show_separator,
    show_session_ready,
    show_transcription,
)
from lib.transcription_filters import (
    normalize_transcription_text,
    should_ignore_transcription,
)
from lib.conversation_logger import ConversationLogger
from drivers.audio_recorder import SoundDeviceRecorder
from drivers.mock_audio_recorder import MockAudioRecorder
from drivers.macos_voice_processing_recorder import MacOSVoiceProcessingRecorder
from services.conversation_manager import InMemoryConversationManager
from services.llm_client import DeepSeekClient
from services.realtime_transcription_client import (
    DashScopeRealtimeTranscriptionClient,
    MockRealtimeTranscriptionClient,
    PlaceholderRealtimeTranscriptionClient,
    RealtimeTranscriptEvent,
)
from services.tts_service import TTSService

logger = get_logger(__name__)


class SessionPlaybackState(Enum):
    LISTENING = "listening"
    IDLE_LISTENING = "listening"
    SPEAKING = "speaking"
    INTERRUPT_PENDING = "interrupt_pending"
    PROCESSING_USER_TURN = "processing_user_turn"


class RealtimeSession:
    """Realtime voice session driven by cloud transcription events."""

    PlaybackState = SessionPlaybackState

    def __init__(
        self,
        config: AssistantConfig,
        use_mock: bool = False,
        *,
        audio_recorder=None,
        aec_debug_collector=None,
        pre_stop_callback=None,
        transcription_client=None,
        llm_client=None,
        conversation_manager=None,
        tts_service=None,
        conv_logger=None,
    ):
        self.config = config
        self.use_mock = use_mock
        self._running = False
        self.aec_debug_collector = aec_debug_collector
        self.pre_stop_callback = pre_stop_callback

        setup_logger(
            "realtime_session",
            config.log_file_path,
            level=config.log_level,
        )

        self.audio_recorder = audio_recorder or self._build_audio_recorder()
        self.transcription_client = (
            transcription_client or self._build_transcription_client()
        )
        self.llm_client = llm_client or DeepSeekClient(
            api_key=config.openai_api_key,
            base_url=config.openai_api_base,
            model=config.openai_model,
        )
        self.conversation_manager = conversation_manager or InMemoryConversationManager(
            max_history_rounds=config.max_conversation_history
        )
        self.conv_logger = conv_logger or ConversationLogger(
            log_path=config.conversation_log_path
        )
        self.tts_service = tts_service or TTSService(config)

        self._state_lock = threading.RLock()
        self._playback_state = self.PlaybackState.IDLE_LISTENING
        self._interrupt_pending = False
        self._interrupt_deadline: Optional[datetime] = None
        self._interrupt_confirm_window = timedelta(
            seconds=self.config.realtime_interrupt_confirm_window
        )
        self._current_tts_interrupted = threading.Event()
        self._turn_queue: queue.Queue[Optional[tuple[str, datetime, str]]] = queue.Queue()
        self._turn_worker: Optional[threading.Thread] = None
        self._turn_worker_started = False
        self._active_assistant_text = ""
        self._last_assistant_text = ""
        self._interrupt_reference_text = ""

        system_prompt = (
            "你是一个可爱风格的助手，需要耐心，喜欢小朋友，返回的语句要口语化适合转语音，不要带有文本风格。"
            "请用简洁明了的语言回答用户的问题。"
            "如果涉及到童话故事、四大名著等故事，请尽量用生动有趣的描述。"
        )
        self.conversation = self.conversation_manager.create_conversation(
            system_prompt=system_prompt
        )

    def _build_audio_recorder(self):
        if self.use_mock:
            return MockAudioRecorder(
                sample_rate=self.config.audio_sample_rate,
                channels=self.config.audio_channels,
                device_index=self.config.audio_device_index,
            )
        if getattr(self.config, "audio_aec_backend", "") == "macos_voice_processing":
            logger.info("Using macOS Voice Processing recorder (hardware AEC)")
            return MacOSVoiceProcessingRecorder(
                sample_rate=self.config.audio_sample_rate,
                channels=self.config.audio_channels,
                device_index=self.config.audio_device_index,
            )
        return SoundDeviceRecorder(
            sample_rate=self.config.audio_sample_rate,
            channels=self.config.audio_channels,
            device_index=self.config.audio_device_index,
        )

    def _build_transcription_client(self):
        if self.use_mock or self.config.realtime_provider == "mock":
            return MockRealtimeTranscriptionClient()
        if self.config.realtime_provider == "dashscope":
            return DashScopeRealtimeTranscriptionClient(self.config)
        return PlaceholderRealtimeTranscriptionClient(self.config)

    def start(self) -> None:
        """Start the single realtime voice session."""
        print_header()
        print_status("正在启动实时语音会话...", "info")
        self.transcription_client.start_session()
        self._running = True
        self._start_turn_worker()

        print_status("实时会话已开始", "success")
        show_separator()
        show_session_ready()

        try:
            events = self.transcription_client.stream_transcripts(
                self._stream_audio_chunks(),
                sample_rate=self.config.audio_sample_rate,
                channels=self.config.audio_channels,
            )

            for event in events:
                if not self._running:
                    break
                self._handle_transcript_event(event)

        except KeyboardInterrupt:
            print_status("\n正在结束实时语音会话...", "info")
        except (AudioDeviceError, ConfigurationError, LLMError) as exc:
            logger.error("Realtime session failed: %s", exc, exc_info=True)
            show_error("实时会话错误", str(exc))
        except Exception as exc:
            logger.error("Unexpected realtime session error: %s", exc, exc_info=True)
            show_error("未知错误", str(exc))
        finally:
            self.stop()

    def stop(self) -> None:
        """Stop the realtime voice session."""
        if not self._running:
            return

        self._running = False
        try:
            if callable(self.pre_stop_callback):
                self.pre_stop_callback()
            self._current_tts_interrupted.set()
            self._turn_queue.put(None)
            if self._turn_worker is not None and self._turn_worker.is_alive():
                self._turn_worker.join(timeout=5)
            if self.tts_service:
                self.tts_service.stop()
                self.tts_service.cleanup()
            self.transcription_client.close()
            self.audio_recorder.close()
            self.llm_client.close()
            self.conversation_manager.close()
        finally:
            print_status("实时会话已结束", "info")

    def _stream_audio_chunks(self):
        for chunk in self.audio_recorder.stream_chunks(
            chunk_duration=self.config.realtime_chunk_duration
        ):
            if not self._running:
                break
            if chunk.size == 0:
                continue
            with self._state_lock:
                state = self._playback_state

            # During TTS apply a local RMS VAD gate: hardware AEC (macOS Voice
            # Processing) suppresses echo to very low RMS values, so only real
            # user speech (barge-in) passes the threshold and reaches STT.
            if state == self.PlaybackState.SPEAKING:
                rms = float(np.sqrt(np.mean(np.asarray(chunk, dtype=np.float32) ** 2)))
                if rms < self.config.audio_barge_in_rms_threshold:
                    continue

            if self.aec_debug_collector is not None:
                rms = float(np.sqrt(np.mean(np.asarray(chunk, dtype=np.float32) ** 2)))
                tts_on = state in {
                    self.PlaybackState.SPEAKING,
                    self.PlaybackState.INTERRUPT_PENDING,
                }
                self.aec_debug_collector.push_live_frame(
                    chunk,
                    sample_rate=self.config.audio_sample_rate,
                    vad={
                        "reference_active": tts_on,
                        "voice_frames": 0,
                        "frames": 0,
                        "raw_rms": rms,
                        "processed_rms": rms,
                        "aec_warmup_active": False,
                        "emitted_samples": int(chunk.size),
                    },
                )
            yield chunk

    def _start_turn_worker(self) -> None:
        self._turn_worker = threading.Thread(
            target=self._turn_worker_loop,
            name="RealtimeSession-TurnWorker",
            daemon=True,
        )
        self._turn_worker.start()
        self._turn_worker_started = True

    def _turn_worker_loop(self) -> None:
        while True:
            item = self._turn_queue.get()
            if item is None:
                self._turn_queue.task_done()
                break

            user_text, timestamp, source = item
            try:
                self._process_user_turn(user_text, timestamp, source)
            finally:
                self._turn_queue.task_done()

    def _dispatch_user_turn(self, user_text: str, timestamp: datetime, source: str) -> None:
        if self._turn_worker_started:
            self._turn_queue.put((user_text, timestamp, source))
            return
        self._process_user_turn(user_text, timestamp, source)

    def _process_user_turn(self, user_text: str, timestamp: datetime, source: str) -> None:
        with self._state_lock:
            self._playback_state = self.PlaybackState.PROCESSING_USER_TURN
            self._current_tts_interrupted.clear()

        response = self._get_llm_response_stream(user_text)
        if response.get("interrupted"):
            show_separator()
            show_session_ready()
            return

        self.conv_logger.log_custom_event(
            "realtime_turn",
            {
                "timestamp": timestamp.isoformat(),
                "source": source,
                "user_input": user_text,
                "assistant_reply": response["content"],
                "latency_ms": response["latency_ms"],
                "output_tokens": response["output_tokens"],
            },
            interaction_id=self.conversation.id,
        )
        show_separator()
        show_session_ready()

    def _handle_transcript_event(self, event: RealtimeTranscriptEvent) -> None:
        self._expire_interrupt_if_needed(event.timestamp)

        if event.event_type == "speech_started":
            self._handle_speech_started()
            return

        if event.event_type == "speech_stopped":
            self._handle_speech_stopped()
            return

        if event.event_type == "partial_transcript":
            self._confirm_interrupt_from_text(
                event.text,
                event.timestamp,
                suppress_echo_transcript=False,
            )
            if self.aec_debug_collector is not None and event.text:
                self.aec_debug_collector.push_transcript_event("partial", event.text)
            return

        if event.event_type != "final_transcript":
            return

        if self.aec_debug_collector is not None and event.text:
            self.aec_debug_collector.push_transcript_event("final_transcript", event.text)

        if self._confirm_interrupt_from_text(
            event.text,
            event.timestamp,
            suppress_echo_transcript=True,
        ):
            return

        normalized_text = normalize_transcription_text(event.text)
        if not normalized_text or should_ignore_transcription(normalized_text):
            if self.aec_debug_collector is not None and event.text:
                self.aec_debug_collector.push_transcript_event("filtered", event.text)
            return

        show_transcription(normalized_text, 0.0)
        if self.aec_debug_collector is not None:
            self.aec_debug_collector.push_transcript_event("user", normalized_text)

        # Stop TTS if still playing — covers the case where speech_started was
        # missed or arrived after the interrupt window expired.
        with self._state_lock:
            still_speaking = self._playback_state in {
                self.PlaybackState.SPEAKING,
                self.PlaybackState.INTERRUPT_PENDING,
            }
            if still_speaking:
                self._current_tts_interrupted.set()
                self._interrupt_pending = False
                self._interrupt_deadline = None
                self._playback_state = self.PlaybackState.IDLE_LISTENING

        if still_speaking:
            print_status("检测到用户输入，停止播报", "info")
            self.tts_service.stop()

        self._dispatch_user_turn(normalized_text, event.timestamp, event.source)

    def _handle_speech_started(self) -> None:
        with self._state_lock:
            if self._playback_state != self.PlaybackState.SPEAKING:
                return
            self._interrupt_pending = True
            self._interrupt_deadline = datetime.now() + self._interrupt_confirm_window
            self._playback_state = self.PlaybackState.INTERRUPT_PENDING
            self._interrupt_reference_text = self._active_assistant_text or self._last_assistant_text

    def _handle_speech_stopped(self) -> None:
        # Keep _interrupt_pending alive so the STT final can still confirm the barge-in.
        # The deadline in _expire_interrupt_if_needed handles spurious noise that produces
        # no STT result.
        pass

    def _confirm_interrupt_from_text(
        self,
        text: str,
        event_time: datetime,
        *,
        suppress_echo_transcript: bool,
    ) -> bool:
        if not text or not text.strip():
            return False

        with self._state_lock:
            if not self._interrupt_pending:
                return False
            if self._interrupt_deadline is not None and event_time > self._interrupt_deadline:
                self._clear_interrupt_pending_locked(self.PlaybackState.SPEAKING)
                return False
            if self._looks_like_tts_echo(text, self._interrupt_reference_text):
                if suppress_echo_transcript:
                    return self._suppress_echo_transcript()
                return False

            self._interrupt_pending = False
            self._interrupt_deadline = None
            self._current_tts_interrupted.set()
            self._playback_state = self.PlaybackState.IDLE_LISTENING

        print_status("检测到打断，停止播报", "info")
        self.tts_service.stop()
        return False

    def _expire_interrupt_if_needed(self, event_time: datetime) -> None:
        with self._state_lock:
            if not self._interrupt_pending or self._interrupt_deadline is None:
                return
            if event_time <= self._interrupt_deadline:
                return
            self._clear_interrupt_pending_locked(self.PlaybackState.SPEAKING)

    def _clear_interrupt_pending_locked(self, fallback_state: SessionPlaybackState) -> None:
        self._interrupt_pending = False
        self._interrupt_deadline = None
        self._playback_state = fallback_state
        self._interrupt_reference_text = ""

    def _suppress_echo_transcript(self) -> bool:
        with self._state_lock:
            self._clear_interrupt_pending_locked(self.PlaybackState.SPEAKING)
        logger.info("Suppressed transcript because it matched active assistant TTS")
        return True

    def _looks_like_tts_echo(self, transcript_text: str, reference_text: str) -> bool:
        candidate = self._normalize_for_echo_compare(transcript_text)
        reference = self._normalize_for_echo_compare(reference_text)
        if len(candidate) < 4 or len(reference) < 4:
            return False
        if candidate in reference or reference in candidate:
            return True
        common = SequenceMatcher(None, candidate, reference).find_longest_match(
            0,
            len(candidate),
            0,
            len(reference),
        ).size
        return common >= max(4, int(len(candidate) * 0.6))

    def _normalize_for_echo_compare(self, text: str) -> str:
        normalized = normalize_transcription_text(text)
        return re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]", "", normalized).lower()

    def _get_llm_response_stream(self, user_text: str) -> dict:
        """Stream LLM response and synthesize TTS sentence by sentence."""
        self.conversation_manager.add_message(
            self.conversation.id,
            role="user",
            content=user_text,
        )
        messages = self.conversation_manager.get_messages_for_llm(self.conversation.id)

        full_content = ""
        latency_ms = 0
        output_tokens = 0
        producer_error: list[Exception] = []
        use_live_tts = self.tts_service.supports_live_streaming()
        sentence_queue: queue.Queue[Optional[str]] = queue.Queue()

        def llm_producer() -> None:
            nonlocal full_content, latency_ms, output_tokens
            try:
                if use_live_tts:
                    self.tts_service.start_live_stream()
                    with self._state_lock:
                        self._playback_state = self.PlaybackState.SPEAKING
                stream = self.llm_client.chat(messages, stream=True)
                sentence_buffer = ""
                first_chunk = True

                for chunk in stream:
                    if self._current_tts_interrupted.is_set():
                        break

                    if chunk.get("is_final"):
                        latency_ms = chunk["latency_ms"]
                        output_tokens = chunk.get("output_tokens", 0)
                        if sentence_buffer.strip():
                            sentence_queue.put(sentence_buffer.strip())
                        break

                    content = chunk["content"]
                    full_content = chunk["full_content"]
                    with self._state_lock:
                        self._active_assistant_text = full_content

                    if first_chunk:
                        print(f"\n{'=' * 60}")
                        print("💬 AI回复:")
                        print(f"{'=' * 60}")
                        first_chunk = False

                    print(content, end="", flush=True)
                    sys.stdout.flush()
                    sentence_buffer += content

                    if use_live_tts:
                        self.tts_service.stream_text_chunk(content)
                        continue

                    if any(punct in sentence_buffer for punct in ["。", "！", "？", "；", "\n"]):
                        for punct in ["。", "！", "？", "；"]:
                            if punct in sentence_buffer:
                                head, tail = sentence_buffer.rsplit(punct, 1)
                                sentence = f"{head}{punct}".strip()
                                sentence_buffer = tail
                                if sentence:
                                    sentence_queue.put(sentence)
                                break
            except Exception as exc:
                producer_error.append(exc)
            finally:
                if use_live_tts and not self._current_tts_interrupted.is_set():
                    try:
                        self.tts_service.finish_live_stream()
                    except Exception as exc:
                        producer_error.append(exc)
                sentence_queue.put(None)

        def tts_consumer() -> None:
            while True:
                sentence = sentence_queue.get()
                if sentence is None or self._current_tts_interrupted.is_set():
                    break
                try:
                    with self._state_lock:
                        self._playback_state = self.PlaybackState.SPEAKING
                    asyncio.run(self.tts_service.speak(sentence, use_cache=True))
                    if not self._current_tts_interrupted.is_set():
                        with self._state_lock:
                            self._playback_state = self.PlaybackState.PROCESSING_USER_TURN
                except Exception as exc:
                    logger.warning("TTS playback failed for sentence: %s", exc)

        producer = threading.Thread(target=llm_producer, name="LLM-Producer")
        consumer = threading.Thread(target=tts_consumer, name="TTS-Consumer")
        producer.start()
        if not use_live_tts:
            consumer.start()
        producer.join()
        if not use_live_tts:
            consumer.join()

        if producer_error:
            exc = producer_error[0]
            if isinstance(exc, LLMError):
                raise exc
            raise LLMError(f"Streaming failed: {exc}") from exc

        if self._current_tts_interrupted.is_set():
            with self._state_lock:
                self._playback_state = self.PlaybackState.IDLE_LISTENING
                self._active_assistant_text = ""
            return {
                "content": full_content,
                "latency_ms": latency_ms,
                "output_tokens": output_tokens,
                "interrupted": True,
            }

        if not full_content.strip():
            raise LLMError("Streaming failed: empty assistant response")

        print()
        print(f"{'=' * 60}")
        print(f"⏱️  响应时间: {latency_ms}ms | 📝 输出: {output_tokens} tokens")
        print(f"{'=' * 60}\n")

        self.conversation_manager.add_message(
            self.conversation.id,
            role="assistant",
            content=full_content,
            token_count=output_tokens,
        )

        with self._state_lock:
            self._playback_state = self.PlaybackState.IDLE_LISTENING
            self._active_assistant_text = ""
            self._last_assistant_text = full_content

        if self.aec_debug_collector is not None and full_content:
            self.aec_debug_collector.push_transcript_event("assistant", full_content)

        return {
            "content": full_content,
            "latency_ms": latency_ms,
            "output_tokens": output_tokens,
            "interrupted": False,
        }
