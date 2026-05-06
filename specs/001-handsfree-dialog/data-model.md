# Data Model: Hands-Free Conversation Mode

## VoiceActivityEvent
- **Purpose**: Represents one detection decision window from the continuous listener.
- **Fields**:
  - `id: UUID`
  - `timestamp: datetime`
  - `rms: float` – raw RMS energy for the window
  - `threshold: float` – adaptive cut-off used when evaluating the window
  - `duration_ms: int` – window length (default 100 ms)
  - `triggered: bool` – whether this window contributed to starting a recording session
  - `noise_profile_version: str` – identifier of the noise profile used for calculations
- **Validation**:
  - `duration_ms` must be between 50 and 500
  - `threshold` derived from `NoiseProfile` + margin; cannot be zero
- **Relationships**: Many VoiceActivityEvents belong to one `NoiseProfile` snapshot; several consecutive triggered windows create a `DialogueTurn`.

## DialogueTurn
- **Purpose**: Captures one autonomous conversation round started via VAD.
- **Fields**:
  - `id: UUID`
  - `conversation_id: UUID`
  - `voice_activity_trigger: VoiceActivityEvent`
  - `audio: AudioRecording` reference (path + duration)
  - `transcription: str`
  - `response: str`
  - `started_at: datetime`
  - `ended_at: datetime`
  - `control_command: Optional[Literal["开启对话","关闭对话"]]`
  - `status: Literal["pending","completed","skipped","command"]`
- **Validation**:
  - `ended_at` ≥ `started_at`
  - `control_command` populated only when `status == "command"`
  - `transcription` required unless `status` in {`"pending"`,`"command"`}
- **Relationships**: References existing `Conversation` aggregate (from `conversation_manager`). Logged by `ConversationLogger` for observability.

## SilenceWindow
- **Purpose**: Tracks contiguous silence durations to decide when to stop recording.
- **Fields**:
  - `started_at: datetime`
  - `duration: float` (seconds)
  - `threshold: float`
  - `reset_reason: Literal["voice", "timeout"]`
- **Validation**:
  - `duration` non-negative and capped by `config.silence_threshold`
- **Relationships**: Maintains many-to-one link with an active `DialogueTurn` recording session.

## NoiseProfile
- **Purpose**: Stores calibration data describing ambient noise for adaptive thresholds.
- **Fields**:
  - `id: UUID`
  - `captured_at: datetime`
  - `mean_rms: float`
  - `std_rms: float`
  - `margin: float` (delta to apply when computing trigger threshold)
  - `device_id: Optional[str]`
- **Validation**:
  - `margin` default 6 dB equivalent; must be positive
  - Profile expires after configurable TTL (e.g., 10 min) requiring recalibration
- **Relationships**: Active NoiseProfile referenced by new hands-free controller and each `VoiceActivityEvent`.
