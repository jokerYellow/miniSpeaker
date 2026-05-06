"""Data model classes for voice assistant.

Defines core entities with validation and helper methods.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Literal, Optional
import uuid
import numpy as np


@dataclass
class WakeWordEvent:
    """Wake word detection event."""

    keyword: str
    confidence: float
    timestamp: datetime
    audio_start_index: Optional[int] = None
    detector_name: str = "porcupine"

    def __post_init__(self):
        """Validate data after initialization."""
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(
                f"confidence must be in [0.0, 1.0], got {self.confidence}"
            )


@dataclass
class AudioRecording:
    """Audio recording data."""

    id: str
    audio_data: np.ndarray
    duration: float
    sample_rate: int
    channels: int
    format: str = "int16"
    file_path: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)

    def __post_init__(self):
        """Validate data after initialization."""
        if self.duration <= 0:
            raise ValueError(f"duration must be > 0, got {self.duration}")
        if self.sample_rate <= 0:
            raise ValueError(f"sample_rate must be > 0, got {self.sample_rate}")

    def get_file_size(self) -> int:
        """Get audio data size in bytes."""
        return self.audio_data.nbytes


@dataclass
class TranscriptionResult:
    """Speech recognition result."""

    text: str
    language: str
    audio_id: str
    timestamp: datetime
    processing_time: float
    recognizer: str = "whisper-cpp"
    confidence: Optional[float] = None

    def __post_init__(self):
        """Validate data after initialization."""
        if self.processing_time < 0:
            raise ValueError(
                f"processing_time must be >= 0, got {self.processing_time}"
            )


@dataclass
class Message:
    """Conversation message."""

    role: str
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Optional[dict] = None

    def __post_init__(self):
        """Validate data after initialization."""
        if self.role not in ["user", "assistant", "system"]:
            raise ValueError(
                f"role must be user/assistant/system, got {self.role}"
            )
        if not self.content:
            raise ValueError("content cannot be empty")

    def to_dict(self) -> dict:
        """Convert to dictionary for API calls."""
        return {"role": self.role, "content": self.content}


@dataclass
class Conversation:
    """Conversation session."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    messages: List[Message] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    max_history: int = 10
    metadata: dict = field(default_factory=dict)

    def add_message(self, message: Message):
        """Add message and update timestamp."""
        self.messages.append(message)
        self.updated_at = datetime.now()

    def get_message_count(self) -> int:
        """Get total message count."""
        return len(self.messages)

    def get_round_count(self) -> int:
        """Get conversation round count (user-assistant pairs)."""
        return sum(1 for msg in self.messages if msg.role == "user")

    def get_api_messages(self) -> List[dict]:
        """Get messages in API format."""
        return [msg.to_dict() for msg in self.messages]


@dataclass
class VoiceInteraction:
    """Complete voice interaction."""

    id: str
    wake_event: WakeWordEvent
    recording: AudioRecording
    transcription: TranscriptionResult
    user_message: Message
    assistant_message: Message
    total_duration: float
    timestamp: datetime
    status: str = "success"
    error_message: Optional[str] = None

    def __post_init__(self):
        """Validate data after initialization."""
        if self.status not in ["success", "failed", "timeout"]:
            raise ValueError(
                f"status must be success/failed/timeout, got {self.status}"
            )
        if self.status == "failed" and not self.error_message:
            raise ValueError("error_message required when status is failed")


@dataclass
class ConversationLog:
    """Conversation log for persistence."""

    interaction_id: str
    timestamp: str
    user_input: str
    assistant_reply: str
    audio_file: str
    duration: float
    status: str
    metadata: dict = field(default_factory=dict)

    @classmethod
    def from_interaction(cls, interaction: VoiceInteraction) -> "ConversationLog":
        """Create log from interaction."""
        return cls(
            interaction_id=interaction.id,
            timestamp=interaction.timestamp.isoformat(),
            user_input=interaction.user_message.content,
            assistant_reply=interaction.assistant_message.content,
            audio_file=interaction.recording.file_path or "",
            duration=interaction.total_duration,
            status=interaction.status,
            metadata={
                "wake_confidence": interaction.wake_event.confidence,
                "transcription_time": interaction.transcription.processing_time,
            },
        )

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "interaction_id": self.interaction_id,
            "timestamp": self.timestamp,
            "user_input": self.user_input,
            "assistant_reply": self.assistant_reply,
            "audio_file": self.audio_file,
            "duration": self.duration,
            "status": self.status,
            "metadata": self.metadata,
        }


@dataclass
class VoiceActivityEvent:
    """Represents a single VAD decision window."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=datetime.now)
    rms: float = 0.0
    threshold: float = 0.0
    duration_ms: int = 100
    triggered: bool = False
    noise_profile_version: Optional[str] = None

    def __post_init__(self):
        if self.duration_ms < 50 or self.duration_ms > 500:
            raise ValueError("duration_ms must be between 50 and 500 milliseconds")
        if self.threshold <= 0:
            raise ValueError("threshold must be positive")
        if self.rms < 0:
            raise ValueError("rms must be >= 0")


@dataclass
class DialogueTurn:
    """Single hands-free dialog turn triggered by VAD."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    conversation_id: Optional[str] = None
    voice_activity_trigger: Optional[VoiceActivityEvent] = None
    audio: Optional[AudioRecording] = None
    transcription: Optional[str] = None
    response: Optional[str] = None
    started_at: datetime = field(default_factory=datetime.now)
    ended_at: Optional[datetime] = None
    control_command: Optional[str] = None
    status: Literal["pending", "completed", "skipped", "command"] = "pending"

    def __post_init__(self):
        if self.ended_at and self.ended_at < self.started_at:
            raise ValueError("ended_at cannot be earlier than started_at")
        if self.status == "command" and not self.control_command:
            raise ValueError("control_command required when status is 'command'")
        if self.status in {"completed", "skipped"} and not self.audio:
            raise ValueError("audio reference required once dialog turn is finalized")


@dataclass
class SilenceWindow:
    """Represents a span of silence tracked by VAD."""

    started_at: datetime
    duration: float
    threshold: float
    reset_reason: Literal["voice", "timeout"] = "voice"

    def __post_init__(self):
        if self.duration < 0:
            raise ValueError("duration must be non-negative")
        if self.threshold <= 0:
            raise ValueError("threshold must be positive")


@dataclass
class NoiseProfile:
    """Ambient noise statistics used to derive VAD thresholds."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    captured_at: datetime = field(default_factory=datetime.now)
    mean_rms: float = 0.0
    std_rms: float = 0.0
    margin: float = 6.0
    device_id: Optional[str] = None

    def __post_init__(self):
        if self.mean_rms < 0:
            raise ValueError("mean_rms must be >= 0")
        if self.std_rms < 0:
            raise ValueError("std_rms must be >= 0")
        if self.margin <= 0:
            raise ValueError("margin must be positive")

    @property
    def threshold(self) -> float:
        """Derived RMS threshold for triggering voice activity."""
        return self.mean_rms + self.margin
