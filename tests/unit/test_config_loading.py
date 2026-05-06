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
                "AUDIO_SAMPLE_RATE=16000",
                "AUDIO_CHANNELS=1",
                "MAX_CONVERSATION_HISTORY=12",
                "LOG_LEVEL=INFO",
                f"LOG_FILE={tmp_path / 'assistant.log'}",
                f"CONVERSATION_LOG={tmp_path / 'conversations.jsonl'}",
                f"AUDIO_SAVE_PATH={tmp_path / 'audio'}",
                "LOG_MAX_SIZE_MB=10",
                "CPU_LIMIT_PERCENT=90",
                "MEMORY_LIMIT_MB=500",
                "TTS_ENGINE=edge-tts",
                "TTS_VOICE=zh-CN-XiaoxiaoNeural",
                "TTS_FALLBACK_ENGINE=edge-tts",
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
                "TTS_ENGINE=edge-tts",
                "TTS_VOICE=zh-CN-XiaoxiaoNeural",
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
