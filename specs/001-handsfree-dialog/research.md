# Research Notes: Hands-Free Conversation Mode

## Decision 1: VAD Trigger Strategy
- **Decision**: Reuse `SoundDeviceRecorder.record_with_vad` with adaptive RMS thresholds derived from a 5-second noise calibration window and enforce a 500 ms minimum speech duration before triggering a dialog turn.
- **Rationale**: Recorder already streams 100 ms chunks; adding a calibration pass to compute noise floor + margin keeps implementation simple and satisfies constitution reusability. Enforcing 0.5 s prevents false starts from key clicks or coughs while remaining responsive (<500 ms target).
- **Alternatives considered**:
  - Integrate a third-party VAD (WebRTC, Silero). Rejected for extra dependencies + higher CPU on Pi.
  - Fixed RMS thresholds only. Rejected because ambient noise varies greatly between rooms and times of day.

## Decision 2: Control Phrase Handling via ASR
- **Decision**: Let the continuous VAD→ASR pipeline transcribe every utterance, then intercept phrases “开启对话” / “关闭对话” (and close variants) before any LLM call, treating the entire utterance as a control command that never enters conversation history.
- **Rationale**: No additional keyword engine required (aligns with user request). Text-layer filtering keeps architecture simple and ensures commands don’t leak into LLM context.
- **Alternatives considered**:
  - Add Porcupine keywords in parallel. Rejected because user explicitly wants to rely on existing VAD→ASR flow.
  - Allow mixed command + query in the same utterance. Rejected due to ambiguity and risk of unwanted prompts.

## Decision 3: Startup & Runtime Mode Control
- **Decision**: Introduce a CLI/config flag (e.g., `--handsfree` / `handsfree_enabled`) that sets the assistant to begin in continuous mode, while runtime toggling still available via control phrases and existing keyboard shortcut.
- **Rationale**: Extends current configuration plumbing (AssistantConfig + argparse) without new subsystems; ensures unattended startup launches correct mode.
- **Alternatives considered**:
  - Require manual toggle after launch. Rejected; user needs “直接进入对话模式”.
  - Separate binary for hands-free mode. Rejected to avoid code duplication and keep deployment simple.
