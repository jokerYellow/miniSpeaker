"""Custom exceptions for voice assistant.

This module defines all custom exception types used throughout the application.
"""


class VoiceAssistantError(Exception):
    """Base exception for all voice assistant errors."""

    pass


class AudioDeviceError(VoiceAssistantError):
    """Raised when audio device is unavailable or fails."""

    pass


class RecognitionError(VoiceAssistantError):
    """Raised when transcription or recognition fails."""

    pass


class LLMError(VoiceAssistantError):
    """Raised when LLM API call fails."""

    pass


class WakeWordError(VoiceAssistantError):
    """Raised when wake word detection fails."""

    pass


class ConfigurationError(VoiceAssistantError):
    """Raised when configuration is invalid or missing."""

    pass


class TimeoutError(VoiceAssistantError):
    """Raised when an operation times out."""

    pass


class RealtimeSessionError(VoiceAssistantError):
    """Raised when realtime session setup or streaming fails."""

    pass
