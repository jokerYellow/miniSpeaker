from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from src.services.dashscope_tts_engine import DashScopeTTSEngine
from src.services.tts_service import TTSService


class FakeStreamingEngine:
    def __init__(self):
        self.started = None
        self.chunks = []
        self.finished = False
        self.stopped = False

    def get_name(self):
        return "dashscope"

    def supports_live_streaming(self):
        return True

    def start_live_stream(self, voice: str, speed: float, volume: float):
        self.started = (voice, speed, volume)

    def stream_text_chunk(self, text: str):
        self.chunks.append(text)

    def finish_live_stream(self):
        self.finished = True

    def stop_live_stream(self):
        self.stopped = True


class FakeAudioPlayer:
    def __init__(self):
        self.stop_calls = 0
        self.cleanup_calls = 0

    def stop(self):
        self.stop_calls += 1

    def cleanup(self):
        self.cleanup_calls += 1
        return None


class FakeDashScopeSynthesizer:
    def __init__(self):
        self.calls = []
        self.completed = False
        self.cancelled = False

    def streaming_call(self, text: str):
        self.calls.append(text)

    def streaming_complete(self):
        self.completed = True

    def streaming_cancel(self):
        self.cancelled = True


def build_config():
    return SimpleNamespace(
        tts_engine="dashscope",
        tts_voice="longanhuan",
        tts_speed=1.0,
        tts_volume=0.8,
        tts_cache_enabled=False,
        tts_cache_dir="/tmp/tts_cache",
        audio_output_device=None,
    )


def test_tts_service_delegates_live_streaming_to_engine():
    engine = FakeStreamingEngine()
    service = TTSService(build_config(), engine=engine, audio_player=FakeAudioPlayer())

    assert service.supports_live_streaming() is True

    service.start_live_stream()
    service.stream_text_chunk("你好")
    service.stream_text_chunk("世界")
    service.finish_live_stream()

    assert engine.started == ("longanhuan", 1.0, 0.8)
    assert engine.chunks == ["你好", "世界"]
    assert engine.finished is True


def test_tts_service_stop_stops_audio_player_and_live_stream():
    engine = FakeStreamingEngine()
    player = FakeAudioPlayer()
    service = TTSService(build_config(), engine=engine, audio_player=player)

    service.start_live_stream()
    service.stop()

    assert player.stop_calls == 1
    assert engine.stopped is True


def test_tts_service_cleanup_stops_live_stream_before_player_cleanup():
    engine = FakeStreamingEngine()
    player = FakeAudioPlayer()
    service = TTSService(build_config(), engine=engine, audio_player=player)

    service.start_live_stream()
    service.cleanup()

    assert engine.stopped is True
    assert player.stop_calls == 1
    assert player.cleanup_calls == 1


def test_dashscope_tts_engine_buffers_short_chunks_until_valid_text():
    config = SimpleNamespace(
        audio_output_device=None,
        dashscope_api_key="test-key",
        dashscope_tts_model="cosyvoice-v3-flash",
        dashscope_tts_base_url="wss://dashscope.aliyuncs.com/api-ws/v1/inference",
    )
    engine = DashScopeTTSEngine(config)
    fake = FakeDashScopeSynthesizer()
    engine._build_synthesizer = lambda **kwargs: fake

    engine.start_live_stream("longanhuan", 1.0, 0.8)
    engine.stream_text_chunk("哇")
    engine.stream_text_chunk("你好")
    assert fake.calls == []

    engine.stream_text_chunk("，今天")
    assert fake.calls == ["哇你好，今天"]

    engine.stream_text_chunk("好。")
    assert fake.calls == ["哇你好，今天", "好。"]

    engine.finish_live_stream()
    assert fake.completed is True


def test_dashscope_tts_engine_stop_live_stream_cancels_sdk_stream():
    config = SimpleNamespace(
        audio_output_device=None,
        dashscope_api_key="test-key",
        dashscope_tts_model="cosyvoice-v3-flash",
        dashscope_tts_base_url="wss://dashscope.aliyuncs.com/api-ws/v1/inference",
    )
    engine = DashScopeTTSEngine(config)
    fake = FakeDashScopeSynthesizer()
    engine._build_synthesizer = lambda **kwargs: fake

    engine.start_live_stream("longanhuan", 1.0, 0.8)
    engine.stop_live_stream()

    assert fake.cancelled is True
