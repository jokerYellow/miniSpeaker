# Implementation Plan: Hands-Free Conversation Mode

**Branch**: `001-handsfree-dialog` | **Date**: 2025-11-30 | **Spec**: [specs/001-handsfree-dialog/spec.md](specs/001-handsfree-dialog/spec.md)
**Input**: Feature specification from `/specs/001-handsfree-dialog/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command. See `.specify/templates/commands/plan.md` for the execution workflow.

## Summary

Implement a “no wake word” dialog mode that continuously monitors the microphone with VAD, auto-starts recording when speech is detected, and routes the captured utterance through the existing ASR→LLM pipeline. Users can start the program directly in hands-free mode (CLI flag) or toggle it in runtime by saying control phrases “开启对话” / “关闭对话”, which are recognized from the regular ASR stream and interpreted purely as mode switches.

## Technical Context

**Language/Version**: Python 3.9+ (repo targets 3.9–3.11)  
**Primary Dependencies**: `sounddevice` for streaming audio/VAD, `numpy` for signal math, internal `SoundDeviceRecorder`, `PorcupineDetector` (still used for legacy wake flow), Whisper/FunASR recognizers, DeepSeek/OpenAI compatible LLM client, `pvporcupine` (existing)  
**Storage**: File-based audio artifacts + structured conversation logs on disk  
**Testing**: `pytest` (unit + integration), `black`/`pylint`/`mypy` required by constitution  
**Target Platform**: Raspberry Pi 4B-class Linux device with USB microphone (headless terminal UI)  
**Project Type**: Single Python CLI/service with drivers/services/lib separation  
**Performance Goals**: VAD trigger feedback <500 ms, end-to-end response <20 s p90, mis-trigger rate <1/10 min, uptime ≥2 h continuous monitoring  
**Constraints**: Continuous audio capture must keep CPU <15% idle load, memory footprint <500 MB, offline-capable control flow (no cloud wake dependency), no new hardware  
**Scale/Scope**: Single-user local assistant; concurrency limited to 1 conversation stream per device

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| Modular Architecture | ✅ | Plan confines new behavior to dedicated controller/service + config flag; no circular deps. |
| Code Elegance & Simplicity | ✅ | Target small helpers (<30 lines) with explicit thresholds/constants. |
| Reusability First | ✅ | VAD controller + keyword handler expose interfaces reusable by future modes. |
| Hardware Abstraction | ✅ | Continues to rely on `drivers.audio_recorder` without embedding device logic elsewhere. |
| Observability & Debugging | ✅ | Requirements mandate structured logging per trigger; plan will extend logger usage. |

## Project Structure

## Project Structure

### Documentation (this feature)

```text
specs/[###-feature]/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)
<!--
  ACTION REQUIRED: Replace the placeholder tree below with the concrete layout
  for this feature. Delete unused options and expand the chosen structure with
  real paths (e.g., apps/admin, packages/something). The delivered plan must
  not include Option labels.
-->

```text
src/
├── drivers/
│   ├── audio_recorder.py        # VAD-capable recorder already in place
│   ├── wake_word_detector.py    # Legacy wake detector retained for other modes
│   └── ...
├── services/
│   ├── voice_assistant.py       # Main orchestrator (to host new mode logic)
│   ├── speech_recognition.py    # Whisper/FunASR adapters
│   ├── conversation_manager.py
│   └── ...
├── lib/
│   ├── config.py                # AssistantConfig (will add new knobs)
│   ├── audio_utils.py
│   └── ...
└── main.py                     # CLI entry for toggling modes

tests/
├── unit/
│   ├── test_audio_player.py
│   ├── test_text_preprocessor.py
│   └── test_tts_engines.py
└── integration/
  └── test_tts_flow.py
```

**Structure Decision**: Single Python project with `drivers/`, `services/`, and `lib/`; new hands-free controller will live under `services/` (or as helper in `voice_assistant.py`) plus config additions in `lib/`. Tests will be added under `tests/unit` for logic and `tests/integration` for flow validation.

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

_No constitutional violations identified._

### Phase 0 – Research Summary
- **VAD Triggering**: Adopt adaptive RMS thresholds via calibration while reusing `SoundDeviceRecorder.record_with_vad` (see `research.md`).
- **Control Phrases**: Intercept “开启对话”/“关闭对话” after ASR, treating utterance as command-only (no LLM call).
- **Startup Flag**: Add CLI/config switch to boot directly into hands-free mode.

### Phase 1 – Design & Contracts
- Produced `data-model.md` describing `VoiceActivityEvent`, `DialogueTurn`, `SilenceWindow`, `NoiseProfile`.
- Authored `contracts/handsfree_controller.yaml` documenting optional control API surface.
- Added `quickstart.md` for setup flow (config, CLI flag, verification steps).
- Updated agent context via `.specify/scripts/bash/update-agent-context.sh copilot`.

**Constitution Re-check (post-design)**

| Principle | Status | Notes |
|-----------|--------|-------|
| Modular Architecture | ✅ | New controller remains a service-layer helper with interfaces defined in data model.
| Code Elegance & Simplicity | ✅ | Design favors config-driven thresholds and command intercept helpers <30 LOC.
| Reusability First | ✅ | Control API + config knobs reusable for other modes.
| Hardware Abstraction | ✅ | No direct hardware logic outside `drivers/`.
| Observability & Debugging | ✅ | Logging requirements captured in FR-007 and quickstart troubleshooting.

### Phase 2 – Implementation & Testing Plan
1. **Configuration Layer (lib/config.py + CLI entry)**
  - Add new dataclass fields: `handsfree_enabled`, `handsfree_min_speech`, `handsfree_silence_seconds`, `handsfree_control_phrases`.
  - Extend `main.py` argparse with `--handsfree` / `--recalibrate-noise` flags (update docs + env defaults).
  - Ensure config validation enforces reasonable bounds (0.3 s ≤ min speech ≤ 2 s, etc.).

2. **HandsFreeController Service (services/handsfree_controller.py or embedded helper)**
  - Responsibilities: manage calibration, observe VAD stream, emit `DialogueTurn` events, manage control commands.
  - APIs:
    - `start()` / `stop()` to control listener thread.
    - `on_transcription(text, recording)` hook to filter commands.
    - `toggle(enabled, source)` to integrate CLI + ASR commands + optional HTTP contract.
  - Maintain state machine {`idle`,`calibrating`,`listening`,`recording`,`paused`} with timestamps for logging.

3. **VoiceAssistant Integration (services/voice_assistant.py)**
  - Inject controller once config flag enabled; skip Porcupine start when in hands-free mode.
  - Route `DialogueTurn` events into existing `_transcribe_audio` / `_get_llm_response` pipeline, respecting command-only interactions (Option A decision).
  - Provide fallback to legacy wake word when hands-free disabled or paused.

4. **Control Phrase Flow**
  - Extend transcription handler to check normalized text for command phrases list (support synonyms via config).
  - When commands detected: update controller state, provide audible/text feedback, bypass LLM/log as command event only.
  - Prevent overlapping triggers by adding cooldown (configurable) after each command.

5. **Logging & Observability**
  - Emit structured log entries (`handsfree.event`) with fields: `event_type`, `rms`, `threshold`, `state`, `command`.
  - Update `ConversationLogger` to optionally capture `DialogueTurn` metadata (status, control command) without storing command text.

6. **Testing**
  - **Unit**: Add tests for noise calibration math, command phrase detection, and state transitions (mock recorder/recognizer).
  - **Integration**: Create a simulated audio stream test verifying VAD triggers/resets (can use recorded WAV fixtures) and ensure command utterances skip LLM step.
  - **Manual**: Follow quickstart to verify CLI flag + spoken commands; log steps in `docs/tts_streaming_optimization.md` if relevant.

Deliverables for Phase 2 include updated source files (`lib/config.py`, `src/main.py`, `services/voice_assistant.py`, new `services/handsfree_controller.py`), tests, and documentation updates (README snippet referencing new mode).

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| [e.g., 4th project] | [current need] | [why 3 projects insufficient] |
| [e.g., Repository pattern] | [specific problem] | [why direct DB access insufficient] |
