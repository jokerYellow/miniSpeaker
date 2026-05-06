from __future__ import annotations

from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from src.services.realtime_session import RealtimeSession
from src.services.realtime_transcription_client import RealtimeTranscriptEvent
from lib.exceptions import LLMError


def build_config():
    return SimpleNamespace(
        openai_api_key="test-key",
        openai_api_base="https://example.com/v1",
        openai_model="test-model",
        realtime_provider="mock",
        realtime_language="zh",
        realtime_api_key=None,
        realtime_api_base=None,
        realtime_model=None,
        realtime_chunk_duration=0.2,
        realtime_connect_timeout=10,
        realtime_read_timeout=60,
        audio_sample_rate=16000,
        audio_channels=1,
        audio_device_index=None,
        max_conversation_history=10,
        log_level="INFO",
        log_file_path="logs/test.log",
        conversation_log_path="logs/test-conversations.jsonl",
        audio_save_path="logs/audio",
        log_max_size_mb=10,
        cpu_limit_percent=90,
        memory_limit_mb=500,
        tts_engine="edge-tts",
        tts_voice="zh-CN-XiaoxiaoNeural",
        tts_fallback_engine="edge-tts",
        tts_speed=1.0,
        tts_volume=0.8,
        tts_cache_enabled=False,
        tts_cache_dir="/tmp/tts_cache",
        tts_max_text_length=500,
        tts_timeout=5,
        audio_output_device=None,
    )


class FakeAudioRecorder:
    def __init__(self):
        self.closed = False

    def stream_chunks(self, chunk_duration: float = 0.2):
        del chunk_duration
        yield np.ones(1600, dtype=np.int16)

    def close(self):
        self.closed = True


class FakeTranscriptionClient:
    def __init__(self, events):
        self.events = events
        self.started = False
        self.closed = False

    def start_session(self):
        self.started = True

    def stream_transcripts(self, audio_chunks, *, sample_rate: int, channels: int):
        del sample_rate, channels
        for _chunk in audio_chunks:
            break
        for event in self.events:
            yield event

    def close(self):
        self.closed = True


class FakeLLMClient:
    def __init__(self):
        self.closed = False

    def chat(self, messages, stream: bool = False):
        assert messages
        if stream:
            return iter(
                [
                    {
                        "content": "你好。",
                        "full_content": "你好。",
                        "is_final": False,
                        "latency_ms": 10,
                    },
                    {
                        "content": "",
                        "full_content": "你好。",
                        "is_final": True,
                        "latency_ms": 10,
                        "output_tokens": 2,
                    },
                ]
            )
        raise AssertionError("This test expects streaming chat only")

    def close(self):
        self.closed = True


class FakeTTSService:
    def __init__(self):
        self.spoken = []
        self.cleaned = False

    async def speak(self, text: str, use_cache: bool = True):
        del use_cache
        self.spoken.append(text)
        return True

    def cleanup(self):
        self.cleaned = True

    def supports_live_streaming(self) -> bool:
        return False


class FakeLiveTTSService:
    def __init__(self):
        self.started = False
        self.finished = False
        self.cleaned = False
        self.chunks = []

    def supports_live_streaming(self) -> bool:
        return True

    def start_live_stream(self) -> None:
        self.started = True

    def stream_text_chunk(self, text: str) -> None:
        self.chunks.append(text)

    def finish_live_stream(self) -> None:
        self.finished = True

    def cleanup(self):
        self.cleaned = True


class FailingLLMClient:
    def __init__(self):
        self.closed = False

    def chat(self, messages, stream: bool = False):
        del messages, stream
        raise LLMError("stream failed")

    def close(self):
        self.closed = True


def test_realtime_session_processes_final_transcript():
    config = build_config()
    recorder = FakeAudioRecorder()
    transcriber = FakeTranscriptionClient(
        [
            RealtimeTranscriptEvent(text="你好", is_final=False),
            RealtimeTranscriptEvent(text="请讲一个故事。", is_final=True),
        ]
    )
    llm_client = FakeLLMClient()
    tts_service = FakeTTSService()
    conv_logger = MagicMock()

    session = RealtimeSession(
        config,
        audio_recorder=recorder,
        transcription_client=transcriber,
        llm_client=llm_client,
        tts_service=tts_service,
        conv_logger=conv_logger,
    )

    session.start()

    conversation = session.conversation_manager.get_conversation(session.conversation.id)
    assert transcriber.started is True
    assert recorder.closed is True
    assert llm_client.closed is True
    assert tts_service.cleaned is True
    assert len(tts_service.spoken) == 1
    assert tts_service.spoken[0] == "你好。"
    assert conversation is not None
    assert [message.role for message in conversation.messages] == [
        "system",
        "user",
        "assistant",
    ]
    conv_logger.log_custom_event.assert_called_once()


def test_realtime_session_ignores_empty_final_transcript():
    config = build_config()
    session = RealtimeSession(
        config,
        audio_recorder=FakeAudioRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=FakeTTSService(),
        conv_logger=MagicMock(),
    )

    session._handle_transcript_event(RealtimeTranscriptEvent(text="  ", is_final=True))

    conversation = session.conversation_manager.get_conversation(session.conversation.id)
    assert conversation is not None
    assert len(conversation.messages) == 1


def test_realtime_session_streams_llm_chunks_to_live_tts():
    config = build_config()
    live_tts = FakeLiveTTSService()
    session = RealtimeSession(
        config,
        audio_recorder=FakeAudioRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=live_tts,
        conv_logger=MagicMock(),
    )

    response = session._get_llm_response_stream("请讲一个故事。")

    assert response["content"] == "你好。"
    assert live_tts.started is True
    assert live_tts.finished is True
    assert live_tts.chunks == ["你好。"]


def test_realtime_session_propagates_llm_stream_failure_without_empty_assistant():
    config = build_config()
    session = RealtimeSession(
        config,
        audio_recorder=FakeAudioRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FailingLLMClient(),
        tts_service=FakeTTSService(),
        conv_logger=MagicMock(),
    )

    try:
        session._get_llm_response_stream("请讲一个故事。")
    except LLMError as exc:
        assert "stream failed" in str(exc)
    else:
        raise AssertionError("Expected LLMError to be raised")

    conversation = session.conversation_manager.get_conversation(session.conversation.id)
    assert conversation is not None
    assert [message.role for message in conversation.messages] == ["system", "user"]
