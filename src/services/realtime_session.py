"""Single-entry realtime voice session orchestration."""

from __future__ import annotations

import asyncio
import queue
import sys
import threading
from typing import Optional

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


class RealtimeSession:
    """Realtime voice session driven by cloud transcription events."""

    def __init__(
        self,
        config: AssistantConfig,
        use_mock: bool = False,
        *,
        audio_recorder=None,
        transcription_client=None,
        llm_client=None,
        conversation_manager=None,
        tts_service=None,
        conv_logger=None,
    ):
        self.config = config
        self.use_mock = use_mock
        self._running = False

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

        system_prompt = (
            "你是一个可爱风格的助手，需要耐心，喜欢小朋友，返回的语句要口语化适合转语音，不要带有文本风格。"
            "请用简洁明了的语言回答用户的问题。"
            "如果涉及到童话故事、四大名著等故事，请尽量用生动有趣的描述。"
        )
        self.conversation = self.conversation_manager.create_conversation(
            system_prompt=system_prompt
        )

    def _build_audio_recorder(self):
        recorder_cls = MockAudioRecorder if self.use_mock else SoundDeviceRecorder
        return recorder_cls(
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

        print_status("实时会话已开始", "success")
        show_separator()
        show_session_ready()

        try:
            events = self.transcription_client.stream_transcripts(
                self.audio_recorder.stream_chunks(
                    chunk_duration=self.config.realtime_chunk_duration
                ),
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
            self.transcription_client.close()
            self.audio_recorder.close()
            self.llm_client.close()
            self.conversation_manager.close()
            if self.tts_service:
                self.tts_service.cleanup()
        finally:
            print_status("实时会话已结束", "info")

    def _handle_transcript_event(self, event: RealtimeTranscriptEvent) -> None:
        if not event.is_final:
            return

        normalized_text = normalize_transcription_text(event.text)
        if not normalized_text or should_ignore_transcription(normalized_text):
            return

        show_transcription(normalized_text, 0.0)
        response = self._get_llm_response_stream(normalized_text)
        self.conv_logger.log_custom_event(
            "realtime_turn",
            {
                "timestamp": event.timestamp.isoformat(),
                "source": event.source,
                "user_input": normalized_text,
                "assistant_reply": response["content"],
                "latency_ms": response["latency_ms"],
                "output_tokens": response["output_tokens"],
            },
            interaction_id=self.conversation.id,
        )
        show_separator()
        show_session_ready()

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
                stream = self.llm_client.chat(messages, stream=True)
                sentence_buffer = ""
                first_chunk = True

                for chunk in stream:
                    if chunk.get("is_final"):
                        latency_ms = chunk["latency_ms"]
                        output_tokens = chunk.get("output_tokens", 0)
                        if sentence_buffer.strip():
                            sentence_queue.put(sentence_buffer.strip())
                        break

                    content = chunk["content"]
                    full_content = chunk["full_content"]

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
                if use_live_tts:
                    try:
                        self.tts_service.finish_live_stream()
                    except Exception as exc:
                        producer_error.append(exc)
                sentence_queue.put(None)

        def tts_consumer() -> None:
            while True:
                sentence = sentence_queue.get()
                if sentence is None:
                    break
                try:
                    asyncio.run(self.tts_service.speak(sentence, use_cache=True))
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

        return {
            "content": full_content,
            "latency_ms": latency_ms,
            "output_tokens": output_tokens,
        }
