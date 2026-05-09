from pathlib import Path

import pytest

from src.lib.config import AssistantConfig
from src.lib.exceptions import ConfigurationError


def test_config_loads_realtime_settings(tmp_path):
    env_file = tmp_path / "test.env"
    env_file.write_text(
        "\n".join(
            [
                "DEEPSEEK_API_KEY=test-key",
                "DEEPSEEK_BASE_URL=https://example.com/v1",
                "DEEPSEEK_MODEL=test-model",
                "REALTIME_PROVIDER=mock",
                "REALTIME_LANGUAGE=zh",
                "REALTIME_CHUNK_DURATION=1.2",
                "REALTIME_INTERRUPT_CONFIRM_WINDOW=0.9",
                "REALTIME_BARGE_IN_VERIFY_TIMEOUT_MS=2500",
                "REALTIME_BARGE_IN_MIN_TEXT_LENGTH=3",
                "REALTIME_BARGE_IN_IGNORE_FILLERS=啊,嗯",
                "AUDIO_SAMPLE_RATE=16000",
                "AUDIO_CHANNELS=1",
                "AUDIO_ENABLE_AEC=true",
                "AUDIO_AEC_BACKEND=macos_voice_processing",
                "AUDIO_AEC_STREAM_DELAY_MS=60",
                "AUDIO_AEC_WARMUP_MS=350",
                "AUDIO_AEC_REFERENCE_LEAD_MS=20",
                "AUDIO_BARGE_IN_RMS_THRESHOLD=900",
                "AUDIO_VAD_AGGRESSIVENESS=3",
                "AUDIO_VAD_MIN_VOICE_DURATION_MS=300",
                "AEC_DEBUG_WEB_ENABLED=true",
                "AEC_DEBUG_WEB_PORT=7123",
                "AEC_DEBUG_MAX_WINDOWS=55",
                "MAX_CONVERSATION_HISTORY=12",
                "LOG_LEVEL=INFO",
                f"LOG_FILE={tmp_path / 'assistant.log'}",
                f"CONVERSATION_LOG={tmp_path / 'conversations.jsonl'}",
                f"AUDIO_SAVE_PATH={tmp_path / 'audio'}",
                "LOG_MAX_SIZE_MB=10",
                "CPU_LIMIT_PERCENT=90",
                "MEMORY_LIMIT_MB=500",
                "TTS_ENGINE=dashscope",
                "TTS_VOICE=longanhuan",
                "DASHSCOPE_API_KEY=test-dashscope-key",
                "DASHSCOPE_TTS_MODEL=cosyvoice-v3-flash",
                "DASHSCOPE_TTS_BASE_URL=wss://dashscope.aliyuncs.com/api-ws/v1/inference",
                "TTS_SPEED=1.0",
                "TTS_VOLUME=0.8",
                "TTS_CACHE_ENABLED=false",
                f"TTS_CACHE_DIR={tmp_path / 'cache'}",
                "TTS_MAX_TEXT_LENGTH=500",
                "TTS_TIMEOUT=5",
            ]
        ),
        encoding="utf-8",
    )

    config = AssistantConfig.from_env(str(env_file))

    assert config.realtime_provider == "mock"
    assert config.realtime_language == "zh"
    assert config.realtime_chunk_duration == 1.2
    assert config.realtime_interrupt_confirm_window == 0.9
    assert config.realtime_barge_in_verify_timeout_ms == 2500
    assert config.realtime_barge_in_min_text_length == 3
    assert config.realtime_barge_in_ignore_fillers == ["啊", "嗯"]
    assert config.audio_enable_aec is True
    assert config.audio_aec_backend == "macos_voice_processing"
    assert config.audio_aec_stream_delay_ms == 60
    assert config.audio_aec_warmup_ms == 350
    assert config.audio_aec_reference_lead_ms == 20
    assert config.audio_barge_in_rms_threshold == 900
    assert config.audio_vad_aggressiveness == 3
    assert config.audio_vad_min_voice_duration_ms == 300
    assert config.aec_debug_web_enabled is True
    assert config.aec_debug_web_port == 7123
    assert config.aec_debug_max_windows == 55
    assert config.max_conversation_history == 12


def test_config_rejects_removed_siliconcloud_tts_engine(tmp_path):
    env_file = tmp_path / "test.env"
    env_file.write_text(
        "\n".join(
            [
                "DEEPSEEK_API_KEY=test-key",
                "TTS_ENGINE=siliconcloud",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match="Invalid tts_engine"):
        AssistantConfig.from_env(str(env_file))


def test_config_loads_dashscope_defaults_and_prefers_dashscope_api_key(tmp_path, monkeypatch):
    monkeypatch.setenv("REALTIME_API_KEY", "fallback-key")
    env_file = tmp_path / "dashscope.env"
    env_file.write_text(
        "\n".join(
            [
                "DEEPSEEK_API_KEY=test-key",
                "REALTIME_PROVIDER=dashscope",
                "DASHSCOPE_API_KEY=preferred-key",
                "TTS_ENGINE=dashscope",
                "TTS_VOICE=longanhuan",
            ]
        ),
        encoding="utf-8",
    )

    config = AssistantConfig.from_env(str(env_file))

    assert config.realtime_provider == "dashscope"
    assert config.realtime_api_key == "preferred-key"
    assert config.realtime_api_base == "wss://dashscope.aliyuncs.com/api-ws/v1/realtime"
    assert config.realtime_model == "qwen3-asr-flash-realtime"


def test_config_loads_dashscope_tts_defaults(tmp_path, monkeypatch):
    for key in [
        "TTS_ENGINE",
        "TTS_VOICE",
        "TTS_FALLBACK_ENGINE",
        "DASHSCOPE_TTS_MODEL",
        "DASHSCOPE_TTS_BASE_URL",
    ]:
        monkeypatch.delenv(key, raising=False)

    env_file = tmp_path / "dashscope-tts.env"
    env_file.write_text(
        "\n".join(
            [
                "DEEPSEEK_API_KEY=test-key",
                "REALTIME_PROVIDER=mock",
                "DASHSCOPE_API_KEY=tts-key",
            ]
        ),
        encoding="utf-8",
    )

    config = AssistantConfig.from_env(str(env_file))

    assert config.tts_engine == "dashscope"
    assert config.tts_voice == "longanhuan"
    assert config.dashscope_tts_model == "cosyvoice-v3-flash"
    assert config.dashscope_tts_base_url == "wss://dashscope.aliyuncs.com/api-ws/v1/inference"
