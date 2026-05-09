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
        realtime_interrupt_confirm_window=0.6,
        realtime_barge_in_verify_timeout_ms=2000,
        realtime_barge_in_min_text_length=2,
        realtime_barge_in_ignore_fillers=["啊", "嗯", "呃", "诶", "哦"],
        realtime_turn_detection_threshold=0.5,
        audio_sample_rate=16000,
        audio_channels=1,
        audio_device_index=None,
        audio_enable_aec=True,
        audio_aec_backend="webrtc",
        audio_aec_stream_delay_ms=50,
        audio_barge_in_rms_threshold=800.0,
        audio_vad_aggressiveness=2,
        audio_vad_min_voice_duration_ms=300,
        max_conversation_history=10,
        log_level="INFO",
        log_file_path="logs/test.log",
        conversation_log_path="logs/test-conversations.jsonl",
        audio_save_path="logs/audio",
        log_max_size_mb=10,
        cpu_limit_percent=90,
        memory_limit_mb=500,
        tts_engine="dashscope",
        tts_voice="longanhuan",
        tts_speed=1.0,
        tts_volume=0.8,
        tts_cache_enabled=False,
        tts_cache_dir="/tmp/tts_cache",
        tts_max_text_length=500,
        tts_timeout=5,
        audio_output_device=None,
    )


class FakeAudioRecorder:
    def __init__(self, events=None):
        self.closed = False
        self.stream_calls = []
        self.events = events

    def stream_chunks(self, chunk_duration: float = 0.2):
        self.stream_calls.append(("raw", chunk_duration))
        del chunk_duration
        yield np.ones(1600, dtype=np.int16)

    def close(self):
        if self.events is not None:
            self.events.append("recorder.close")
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
        self.calls = 0

    def chat(self, messages, stream: bool = False):
        self.calls += 1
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
    def __init__(self, events=None):
        self.spoken = []
        self.cleaned = False
        self.stop_calls = 0
        self.events = events

    async def speak(self, text: str, use_cache: bool = True):
        del use_cache
        self.spoken.append(text)
        return True

    def stop(self):
        if self.events is not None:
            self.events.append("tts.stop")
        self.stop_calls += 1

    def cleanup(self):
        if self.events is not None:
            self.events.append("tts.cleanup")
        self.cleaned = True

    def supports_live_streaming(self) -> bool:
        return False


class FakeLiveTTSService:
    def __init__(self):
        self.started = False
        self.finished = False
        self.cleaned = False
        self.chunks = []
        self.stop_calls = 0

    def supports_live_streaming(self) -> bool:
        return True

    def start_live_stream(self) -> None:
        self.started = True

    def stream_text_chunk(self, text: str) -> None:
        self.chunks.append(text)

    def finish_live_stream(self) -> None:
        self.finished = True

    def stop(self):
        self.stop_calls += 1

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


class FakeEchoAwareLLMClient:
    def __init__(self):
        self.closed = False

    def chat(self, messages, stream: bool = False):
        assert messages
        if stream:
            return iter(
                [
                    {
                        "content": "我是豆包，你好呀。",
                        "full_content": "我是豆包，你好呀。",
                        "is_final": False,
                        "latency_ms": 10,
                    },
                    {
                        "content": "",
                        "full_content": "我是豆包，你好呀。",
                        "is_final": True,
                        "latency_ms": 10,
                        "output_tokens": 6,
                    },
                ]
            )
        raise AssertionError("This test expects streaming chat only")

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
    assert recorder.stream_calls[0][0] == "raw"


def test_realtime_session_stops_tts_before_closing_audio_recorder():
    events = []
    config = build_config()
    session = RealtimeSession(
        config,
        audio_recorder=FakeAudioRecorder(events=events),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=FakeTTSService(events=events),
        conv_logger=MagicMock(),
    )
    session._running = True

    session.stop()

    assert events[:3] == ["tts.stop", "tts.cleanup", "recorder.close"]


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


def test_realtime_session_marks_interrupt_pending_without_text_confirmation():
    config = build_config()
    tts_service = FakeTTSService()
    session = RealtimeSession(
        config,
        audio_recorder=FakeAudioRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=tts_service,
        conv_logger=MagicMock(),
    )

    session._playback_state = session.PlaybackState.SPEAKING
    session._handle_transcript_event(
        RealtimeTranscriptEvent.speech_started(source="dashscope-realtime")
    )

    assert tts_service.stop_calls == 0
    assert session._playback_state == session.PlaybackState.INTERRUPT_PENDING


def test_realtime_session_interrupts_on_partial_transcript_during_playback():
    config = build_config()
    tts_service = FakeTTSService()
    session = RealtimeSession(
        config,
        audio_recorder=FakeAudioRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=tts_service,
        conv_logger=MagicMock(),
    )

    session._playback_state = session.PlaybackState.SPEAKING
    session._handle_transcript_event(
        RealtimeTranscriptEvent.speech_started(source="dashscope-realtime")
    )
    session._handle_transcript_event(
        RealtimeTranscriptEvent.partial_transcript("等等", source="dashscope-realtime")
    )

    assert tts_service.stop_calls == 1
    assert session._playback_state == session.PlaybackState.IDLE_LISTENING


def test_realtime_session_interrupts_and_processes_new_final_transcript():
    config = build_config()
    tts_service = FakeTTSService()
    session = RealtimeSession(
        config,
        audio_recorder=FakeAudioRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=tts_service,
        conv_logger=MagicMock(),
    )

    session._playback_state = session.PlaybackState.SPEAKING
    session._handle_transcript_event(
        RealtimeTranscriptEvent.speech_started(source="dashscope-realtime")
    )
    session._handle_transcript_event(
        RealtimeTranscriptEvent.final_transcript("请停一下", source="dashscope-realtime")
    )

    conversation = session.conversation_manager.get_conversation(session.conversation.id)
    assert tts_service.stop_calls == 1
    assert tts_service.spoken == ["你好。"]
    assert [message.role for message in conversation.messages] == [
        "system",
        "user",
        "assistant",
    ]


def test_realtime_session_ignores_speech_started_while_not_speaking():
    config = build_config()
    tts_service = FakeTTSService()
    session = RealtimeSession(
        config,
        audio_recorder=FakeAudioRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=tts_service,
        conv_logger=MagicMock(),
    )

    session._handle_transcript_event(
        RealtimeTranscriptEvent.speech_started(source="dashscope-realtime")
    )

    assert tts_service.stop_calls == 0


def test_realtime_session_stops_tts_on_final_transcript_without_prior_speech_started():
    """When a final transcript arrives while TTS is SPEAKING (no speech_started/interrupt path),
    TTS should be stopped before the user turn is dispatched."""
    config = build_config()
    tts_service = FakeTTSService()
    session = RealtimeSession(
        config,
        audio_recorder=FakeAudioRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=tts_service,
        conv_logger=MagicMock(),
    )
    session._playback_state = session.PlaybackState.SPEAKING

    session._handle_transcript_event(
        RealtimeTranscriptEvent.final_transcript("李白乘舟将欲行。", source="dashscope-realtime")
    )

    assert tts_service.stop_calls == 1
    assert session._playback_state == session.PlaybackState.IDLE_LISTENING


def test_realtime_session_mutes_audio_chunks_while_tts_is_speaking():
    """Low-RMS chunks (AEC-suppressed TTS echo) are dropped during SPEAKING state."""
    config = build_config()
    config.audio_barge_in_rms_threshold = 800.0

    class LowRmsRecorder:
        def __init__(self):
            self.closed = False

        def stream_chunks(self, chunk_duration: float = 0.2):
            # RMS of np.full(1600, 10) ≈ 10, well below threshold
            yield np.full(1600, 10, dtype=np.int16)
            yield np.full(1600, 10, dtype=np.int16)

        def close(self):
            self.closed = True

    session = RealtimeSession(
        config,
        audio_recorder=LowRmsRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=FakeTTSService(),
        conv_logger=MagicMock(),
    )
    session._running = True
    session._playback_state = session.PlaybackState.SPEAKING

    chunks = list(session._stream_audio_chunks())

    assert chunks == []


def test_realtime_session_passes_high_rms_chunks_while_tts_is_speaking():
    """High-RMS chunks (real user speech) pass the VAD gate during SPEAKING state."""
    config = build_config()
    config.audio_barge_in_rms_threshold = 800.0

    class HighRmsRecorder:
        def __init__(self):
            self.closed = False

        def stream_chunks(self, chunk_duration: float = 0.2):
            # RMS of np.full(1600, 2000) = 2000, above threshold
            yield np.full(1600, 2000, dtype=np.int16)

        def close(self):
            self.closed = True

    session = RealtimeSession(
        config,
        audio_recorder=HighRmsRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=FakeTTSService(),
        conv_logger=MagicMock(),
    )
    session._running = True
    session._playback_state = session.PlaybackState.SPEAKING

    chunks = list(session._stream_audio_chunks())

    assert len(chunks) == 1


def test_realtime_session_passes_audio_chunks_when_not_speaking():
    """Audio chunks pass through to STT when not in TTS playback state."""
    config = build_config()
    recorder = FakeAudioRecorder()
    session = RealtimeSession(
        config,
        audio_recorder=recorder,
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=FakeTTSService(),
        conv_logger=MagicMock(),
    )
    session._running = True
    session._playback_state = session.PlaybackState.IDLE_LISTENING

    chunks = list(session._stream_audio_chunks())

    assert len(chunks) == 1


def test_realtime_session_passes_audio_during_interrupt_pending():
    """During INTERRUPT_PENDING, all audio passes through so DashScope completes transcript."""
    config = build_config()
    config.audio_barge_in_rms_threshold = 800.0

    class LowRmsRecorder:
        def __init__(self):
            self.closed = False

        def stream_chunks(self, chunk_duration: float = 0.2):
            yield np.full(1600, 10, dtype=np.int16)

        def close(self):
            self.closed = True

    session = RealtimeSession(
        config,
        audio_recorder=LowRmsRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=FakeTTSService(),
        conv_logger=MagicMock(),
    )
    session._running = True
    session._playback_state = session.PlaybackState.INTERRUPT_PENDING

    chunks = list(session._stream_audio_chunks())

    assert len(chunks) == 1


def test_realtime_session_shows_ready_after_interrupted_response(capsys):
    config = build_config()
    session = RealtimeSession(
        config,
        audio_recorder=FakeAudioRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=FakeTTSService(),
        conv_logger=MagicMock(),
    )
    session._get_llm_response_stream = lambda user_text: {
        "content": "",
        "latency_ms": 0,
        "output_tokens": 0,
        "interrupted": True,
    }

    session._process_user_turn("你好", RealtimeTranscriptEvent.final_transcript("你好").timestamp, "test")

    output = capsys.readouterr().out
    assert "实时会话进行中，按 Ctrl+C 结束" in output


def test_realtime_session_does_not_interrupt_on_echoed_tts_transcript():
    config = build_config()
    tts_service = FakeLiveTTSService()
    session = RealtimeSession(
        config,
        audio_recorder=FakeAudioRecorder(),
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeEchoAwareLLMClient(),
        tts_service=tts_service,
        conv_logger=MagicMock(),
    )

    session._start_turn_worker()
    session._dispatch_user_turn("你好", RealtimeTranscriptEvent.final_transcript("你好").timestamp, "test")
    session._turn_queue.join()

    session._handle_transcript_event(
        RealtimeTranscriptEvent.speech_started(source="dashscope-realtime")
    )
    session._handle_transcript_event(
        RealtimeTranscriptEvent.partial_transcript("我呀，我是豆包", source="dashscope-realtime")
    )
    session._handle_transcript_event(
        RealtimeTranscriptEvent.final_transcript("我呀，我是豆包。", source="dashscope-realtime")
    )

    conversation = session.conversation_manager.get_conversation(session.conversation.id)
    assert tts_service.stop_calls == 0
    assert [message.role for message in conversation.messages] == [
        "system",
        "user",
        "assistant",
    ]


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


def test_realtime_session_uses_macos_voice_processing_backend(monkeypatch, caplog):
    config = build_config()
    config.realtime_provider = "dashscope"
    config.tts_engine = "dashscope"
    config.audio_aec_backend = "macos_voice_processing"
    caplog.set_level("INFO")
    created = {}

    class FakeMacRecorder:
        def __init__(self, **kwargs):
            created.update(kwargs)

        def close(self):
            pass

    monkeypatch.setattr("src.services.realtime_session.MacOSVoiceProcessingRecorder", FakeMacRecorder)

    session = RealtimeSession(
        config,
        use_mock=False,
        transcription_client=FakeTranscriptionClient([]),
        llm_client=FakeLLMClient(),
        tts_service=FakeTTSService(),
        conv_logger=MagicMock(),
    )

    assert "macOS Voice Processing recorder" in caplog.text
    assert created["sample_rate"] == config.audio_sample_rate
    assert created["channels"] == config.audio_channels
    session.stop()
