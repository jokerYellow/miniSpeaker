from __future__ import annotations

from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from src.services.realtime_transcription_client import (
    DashScopeRealtimeTranscriptionClient,
)


def build_config():
    return SimpleNamespace(
        realtime_provider="dashscope",
        realtime_language="zh",
        realtime_api_key="dashscope-test-key",
        realtime_api_base="wss://dashscope.aliyuncs.com/api-ws/v1/realtime",
        realtime_model="qwen3-asr-flash-realtime",
        audio_sample_rate=16000,
        realtime_connect_timeout=10,
        realtime_read_timeout=60,
    )


class FakeConversation:
    def __init__(self, model, callback, headers=None, workspace=None, url=None, api_key=None, additional_params=None):
        del headers, workspace, additional_params
        self.model = model
        self.callback = callback
        self.url = url
        self.api_key = api_key
        self.connected = False
        self.updated = None
        self.appended_audio = []
        self.end_calls = 0
        self.close_calls = 0

    def connect(self):
        self.connected = True
        self.callback.on_open()
        self.callback.on_event(
            {
                "type": "session.created",
                "session": {"id": "session-1"},
            }
        )

    def update_session(self, **kwargs):
        self.updated = kwargs

    def append_audio(self, audio_b64: str):
        self.appended_audio.append(audio_b64)
        self.callback.on_event({"type": "input_audio_buffer.speech_started"})
        self.callback.on_event(
            {
                "type": "conversation.item.input_audio_transcription.text",
                "text": "测试",
                "stash": "一下",
            }
        )
        self.callback.on_event(
            {
                "type": "conversation.item.input_audio_transcription.completed",
                "transcript": "测试转录结果",
            }
        )
        self.callback.on_event({"type": "input_audio_buffer.speech_stopped"})

    def end_session(self, timeout: int = 20):
        del timeout
        self.end_calls += 1

    def close(self):
        self.close_calls += 1


def test_dashscope_client_emits_realtime_events_from_callback():
    client = DashScopeRealtimeTranscriptionClient(
        build_config(),
        conversation_factory=FakeConversation,
    )

    client.start_session()

    events = list(
        client.stream_transcripts(
            [np.ones(1600, dtype=np.int16)],
            sample_rate=16000,
            channels=1,
        )
    )

    assert [event.event_type for event in events] == [
        "speech_started",
        "partial_transcript",
        "final_transcript",
        "speech_stopped",
    ]
    assert events[1].text == "测试"
    assert events[1].metadata.get("full_text") == "测试一下"
    assert events[2].text == "测试转录结果"
    assert events[2].is_final is True
    assert events[2].source == "dashscope-realtime"
    assert client._conversation.connected is True
    assert client._conversation.updated is not None


def test_dashscope_client_close_is_idempotent():
    client = DashScopeRealtimeTranscriptionClient(
        build_config(),
        conversation_factory=FakeConversation,
    )

    client.start_session()
    client.close()
    client.close()

    assert client._conversation.end_calls == 1
    assert client._conversation.close_calls == 1
