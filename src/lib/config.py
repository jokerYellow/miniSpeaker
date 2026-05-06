"""Configuration management for voice assistant.

Loads configuration from environment variables and provides validation.
"""

import os
from dataclasses import dataclass
from typing import Optional
from pathlib import Path
from dotenv import load_dotenv

from .exceptions import ConfigurationError


@dataclass
class AssistantConfig:
    """System configuration loaded from environment variables."""

    # API Configuration
    openai_api_key: str
    openai_api_base: str
    openai_model: str

    # Realtime Transcription Configuration
    realtime_provider: str = "placeholder"
    realtime_language: str = "zh"
    realtime_api_key: Optional[str] = None
    realtime_api_base: Optional[str] = "wss://dashscope.aliyuncs.com/api-ws/v1/realtime"
    realtime_model: Optional[str] = "qwen3-asr-flash-realtime"
    realtime_chunk_duration: float = 0.8
    realtime_connect_timeout: int = 10
    realtime_read_timeout: int = 60
    dashscope_api_key: Optional[str] = None

    # Audio Configuration
    audio_sample_rate: int = 16000
    audio_channels: int = 1
    audio_device_index: Optional[int] = None

    # Conversation Configuration
    max_conversation_history: int = 10

    # Logging Configuration
    log_level: str = "INFO"
    log_file_path: str = "logs/assistant.log"
    conversation_log_path: str = "logs/conversations.json"
    audio_save_path: str = "logs/audio"
    log_max_size_mb: int = 10

    # System Configuration
    cpu_limit_percent: int = 90
    memory_limit_mb: int = 500

    # TTS Configuration
    tts_engine: str = "dashscope"
    tts_voice: str = "longanhuan"
    tts_fallback_engine: str = "edge-tts"
    dashscope_tts_model: str = "cosyvoice-v3-flash"
    dashscope_tts_base_url: str = "wss://dashscope.aliyuncs.com/api-ws/v1/inference"
    tts_speed: float = 1.0
    tts_volume: float = 0.8
    tts_cache_enabled: bool = True
    tts_cache_dir: str = "/tmp/tts_cache"
    tts_max_text_length: int = 500
    tts_timeout: int = 5
    audio_output_device: Optional[str] = None

    def __post_init__(self):
        """Validate configuration after initialization."""
        self._validate()

    def _validate(self):
        """Validate configuration values."""
        # Validate realtime provider
        if self.realtime_provider not in ["placeholder", "mock", "dashscope"]:
            raise ConfigurationError(
                f"Invalid realtime_provider: {self.realtime_provider}. "
                f"Must be 'placeholder', 'mock', or 'dashscope'"
            )

        if self.realtime_provider == "dashscope" and not self.realtime_api_key:
            raise ConfigurationError(
                "DASHSCOPE_API_KEY or REALTIME_API_KEY is required for REALTIME_PROVIDER=dashscope"
            )

        if not 0.1 <= self.realtime_chunk_duration <= 5.0:
            raise ConfigurationError(
                "realtime_chunk_duration must be between 0.1s and 5.0s"
            )

        if self.audio_sample_rate <= 0:
            raise ConfigurationError(
                f"audio_sample_rate must be > 0, got {self.audio_sample_rate}"
            )

        if self.max_conversation_history <= 0:
            raise ConfigurationError(
                f"max_conversation_history must be > 0, got {self.max_conversation_history}"
            )

        # Validate TTS configuration
        if self.tts_engine not in ["edge-tts", "dashscope"]:
            raise ConfigurationError(
                f"Invalid tts_engine: {self.tts_engine}. Must be 'edge-tts' or 'dashscope'"
            )

        if self.tts_engine == "dashscope" and not self.dashscope_api_key:
            raise ConfigurationError(
                "DASHSCOPE_API_KEY or REALTIME_API_KEY is required for TTS_ENGINE=dashscope"
            )

        if not 0.5 <= self.tts_speed <= 2.0:
            raise ConfigurationError(
                f"tts_speed must be between 0.5 and 2.0, got {self.tts_speed}"
            )

        if not 0.0 <= self.tts_volume <= 1.0:
            raise ConfigurationError(
                f"tts_volume must be between 0.0 and 1.0, got {self.tts_volume}"
            )

        # Create TTS cache directory if enabled
        if self.tts_cache_enabled:
            Path(self.tts_cache_dir).mkdir(parents=True, exist_ok=True)

        # Validate API key is not empty
        if not self.openai_api_key:
            raise ConfigurationError("DEEPSEEK_API_KEY is required")

        # Create log directories if they don't exist
        Path(self.log_file_path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.conversation_log_path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.audio_save_path).mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_env(cls, env_file: Optional[str] = None) -> "AssistantConfig":
        """Load configuration from environment variables.

        Args:
            env_file: Path to .env file (default: config/.env)

        Returns:
            AssistantConfig instance

        Raises:
            ConfigurationError: If required variables are missing or invalid
        """
        # Load .env file
        if env_file is None:
            env_file = "config/.env"

        if Path(env_file).exists():
            load_dotenv(env_file, override=True)
        else:
            # Try alternative location
            alt_env = ".env"
            if Path(alt_env).exists():
                load_dotenv(alt_env, override=True)

        # Load required variables
        try:
            config = cls(
                # API
                openai_api_key=os.getenv("DEEPSEEK_API_KEY", ""),
                openai_api_base=os.getenv(
                    "DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1"
                ),
                openai_model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
                # Realtime transcription
                realtime_provider=os.getenv("REALTIME_PROVIDER", "placeholder"),
                realtime_language=os.getenv("REALTIME_LANGUAGE", "zh"),
                realtime_api_key=os.getenv("DASHSCOPE_API_KEY")
                or os.getenv("REALTIME_API_KEY"),
                realtime_api_base=os.getenv(
                    "REALTIME_API_BASE",
                    "wss://dashscope.aliyuncs.com/api-ws/v1/realtime",
                ),
                realtime_model=os.getenv(
                    "REALTIME_MODEL",
                    "qwen3-asr-flash-realtime",
                ),
                realtime_chunk_duration=float(
                    os.getenv("REALTIME_CHUNK_DURATION", "0.8")
                ),
                realtime_connect_timeout=int(
                    os.getenv("REALTIME_CONNECT_TIMEOUT", "10")
                ),
                realtime_read_timeout=int(
                    os.getenv("REALTIME_READ_TIMEOUT", "60")
                ),
                dashscope_api_key=os.getenv("DASHSCOPE_API_KEY")
                or os.getenv("REALTIME_API_KEY"),
                # Audio
                audio_sample_rate=int(os.getenv("AUDIO_SAMPLE_RATE", "16000")),
                audio_channels=int(os.getenv("AUDIO_CHANNELS", "1")),
                audio_device_index=int(os.getenv("AUDIO_DEVICE_INDEX"))
                if os.getenv("AUDIO_DEVICE_INDEX")
                else None,
                # Conversation
                max_conversation_history=int(os.getenv("MAX_CONVERSATION_HISTORY", "10")),
                # Logging
                log_level=os.getenv("LOG_LEVEL", "INFO"),
                log_file_path=os.getenv("LOG_FILE", "logs/assistant.log"),
                conversation_log_path=os.getenv(
                    "CONVERSATION_LOG", "logs/conversations.json"
                ),
                audio_save_path=os.getenv("AUDIO_SAVE_PATH", "logs/audio"),
                log_max_size_mb=int(os.getenv("LOG_MAX_SIZE_MB", "10")),
                # System
                cpu_limit_percent=int(os.getenv("CPU_LIMIT_PERCENT", "90")),
                memory_limit_mb=int(os.getenv("MEMORY_LIMIT_MB", "500")),
                # TTS
                tts_engine=os.getenv("TTS_ENGINE", "dashscope"),
                tts_voice=os.getenv("TTS_VOICE", "longanhuan"),
                tts_fallback_engine=os.getenv("TTS_FALLBACK_ENGINE", "edge-tts"),
                dashscope_tts_model=os.getenv(
                    "DASHSCOPE_TTS_MODEL", "cosyvoice-v3-flash"
                ),
                dashscope_tts_base_url=os.getenv(
                    "DASHSCOPE_TTS_BASE_URL",
                    "wss://dashscope.aliyuncs.com/api-ws/v1/inference",
                ),
                tts_speed=float(os.getenv("TTS_SPEED", "1.0")),
                tts_volume=float(os.getenv("TTS_VOLUME", "0.8")),
                tts_cache_enabled=os.getenv("TTS_CACHE_ENABLED", "true").lower() == "true",
                tts_cache_dir=os.getenv("TTS_CACHE_DIR", "/tmp/tts_cache"),
                tts_max_text_length=int(os.getenv("TTS_MAX_TEXT_LENGTH", "500")),
                tts_timeout=int(os.getenv("TTS_TIMEOUT", "5")),
                audio_output_device=os.getenv("AUDIO_OUTPUT_DEVICE") or None,
            )
            return config
        except ValueError as e:
            raise ConfigurationError(f"Invalid configuration value: {e}") from e
