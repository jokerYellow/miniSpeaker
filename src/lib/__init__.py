"""Library package for voice assistant utilities."""

from .config import AssistantConfig
from .exceptions import (
    VoiceAssistantError,
    AudioDeviceError,
    RecognitionError,
    LLMError,
    ConfigurationError,
    TimeoutError,
    RealtimeSessionError,
)
from .logger import (
    setup_logger,
    get_logger,
    log_with_context,
)
from .audio_utils import (
    save_audio_to_wav,
    load_audio_from_wav,
    detect_silence,
    calculate_duration,
    generate_audio_filename,
    convert_to_mono,
    normalize_audio,
)
from .data_models import (
    WakeWordEvent,
    AudioRecording,
    TranscriptionResult,
    Message,
    Conversation,
    VoiceInteraction,
    ConversationLog,
)
from .conversation_logger import ConversationLogger
from .display import (
    print_header,
    print_status,
    show_transcription,
    show_llm_response,
    show_error,
    show_session_ready,
    show_separator,
    show_conversation_summary,
    show_context_trimmed,
)

__all__ = [
    # Config
    "AssistantConfig",
    # Exceptions
    "VoiceAssistantError",
    "AudioDeviceError",
    "RecognitionError",
    "LLMError",
    "ConfigurationError",
    "TimeoutError",
    "RealtimeSessionError",
    # Logger
    "setup_logger",
    "get_logger",
    "log_with_context",
    # Audio Utils
    "save_audio_to_wav",
    "load_audio_from_wav",
    "detect_silence",
    "calculate_duration",
    "generate_audio_filename",
    "convert_to_mono",
    "normalize_audio",
    # Data Models
    "WakeWordEvent",
    "AudioRecording",
    "TranscriptionResult",
    "Message",
    "Conversation",
    "VoiceInteraction",
    "ConversationLog",
    # Logging
    "ConversationLogger",
    # Display
    "print_header",
    "print_status",
    "show_transcription",
    "show_llm_response",
    "show_error",
    "show_session_ready",
    "show_separator",
    "show_conversation_summary",
    "show_context_trimmed",
]
