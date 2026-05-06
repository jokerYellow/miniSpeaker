# Tasks: Hands-Free Conversation Mode

**Input**: Design documents from `/specs/001-handsfree-dialog/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Include targeted unit/integration coverage called out per user story (aligns with plan.md Phase 2 testing guidance).

**Organization**: Tasks are grouped by user story to keep each slice independently implementable and testable.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Repository-level prep so later work has docs, config, and fixtures ready.

- [X] T001 Update hands-free prerequisites and quickstart link in `README.md` (usage, hardware, CLI hint)
- [X] T002 Add `HANDSFREE_*` defaults and documentation comments to `config/.env.example`
- [X] T003 Create `tests/fixtures/audio/handsfree/README.md` describing how to capture short clean/noisy WAV samples for upcoming tests

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core configuration, data structures, and calibration helpers required before any user story work.

- [X] T004 Extend `lib/config.py` / `AssistantConfig.from_env` with hands-free flags (`handsfree_enabled`, `min_speech`, `silence_seconds`, `control_phrases`) plus bounds validation
- [X] T005 Wire new CLI switches (`--handsfree`, `--recalibrate-noise`) and environment overrides in `src/main.py`
- [X] T006 Implement `VoiceActivityEvent`, `DialogueTurn`, `SilenceWindow`, `NoiseProfile` dataclasses + serialization helpers in `lib/data_models.py`
- [X] T007 Add adaptive noise calibration utility (5s sample → RMS threshold) in `lib/audio_utils.py` and expose via `drivers/audio_recorder.py`
- [X] T008 Introduce structured `handsfree.event` logger configuration in `lib/logger.py` (fields: state, rms, threshold, command, latency)

**Checkpoint**: All downstream tasks can assume config parsing, data models, and calibration utilities exist.

---

## Phase 3: User Story 1 – Natural Hands-Free Query (Priority: P1) 🎯 MVP

**Goal**: Detect speech via VAD, auto-record, transcribe, and answer without a wake word.

**Independent Test**: Start assistant with `--handsfree`, speak “明天上海天气如何”，observe status transitions (待机→监听→识别→回答) and final LLM reply without manual toggles.

### Tests (write first, ensure they fail)
- [X] T009 [P] [US1] Add calibration + trigger unit tests (`tests/unit/test_handsfree_calibration.py`) covering noise profile math & min speech gating
- [X] T010 [P] [US1] Create integration test simulating VAD→ASR flow with fixture WAV in `tests/integration/test_handsfree_trigger.py`

### Implementation
- [X] T011 [P] [US1] Implement `services/handsfree_controller.py` with calibration workflow, VAD loop, and state machine (`idle|calibrating|listening|recording`)
- [X] T012 [US1] Integrate controller lifecycle into `services/voice_assistant.py` (startup, graceful stop, fallback to wake detector when disabled)
- [X] T013 [US1] Pipe controller recording outputs into existing `_transcribe_audio` and `_get_llm_response_stream` methods in `services/voice_assistant.py`
- [X] T013A [US1] Filter empty/short transcriptions before LLM calls and adjust assistant system提示 style
- [ ] T014 [US1] Persist DialogueTurn metadata (trigger timestamps, audio path, duration) in `lib/conversation_logger.py`
- [ ] T015 [US1] Surface new statuses (“检测到语音”“免唤醒暂停”) in `lib/display.py` for terminal feedback

**Checkpoint**: User can complete one fully hands-free Q&A round; tests T009–T010 pass.

---

## Phase 4: User Story 2 – Noise Rejection In Shared Spaces (Priority: P2)

**Goal**: Maintain silence in noisy rooms unless near-field voice is detected; provide observability + controls for recalibration.

**Independent Test**: Run assistant during background music; confirm no triggers. Issue recalibration command/HTTP call, then speak near mic and observe single trigger plus logged suppression counts.

### Tests
- [ ] T016 [P] [US2] Add suppression regression test feeding noisy fixture to controller (`tests/unit/test_handsfree_suppression.py`) and verify no DialogueTurn emitted
- [ ] T017 [P] [US2] Integration test for `/handsfree/calibration` + `/handsfree/status` contract in `tests/integration/test_handsfree_contract.py`

### Implementation
- [ ] T018 [US2] Implement recalibration invocation (CLI flag + runtime command) and suppression metrics tracking inside `services/handsfree_controller.py`
- [ ] T019 [US2] Serve contract endpoints defined in `specs/001-handsfree-dialog/contracts/handsfree_controller.yaml` via lightweight HTTP handler (e.g., `services/handsfree_controller_api.py`)
- [ ] T020 [US2] Emit structured “suppressed noise” events + rolling counters in `lib/logger.py`/`logs/`
- [ ] T021 [US2] Update `docs/quickstart.md` troubleshooting & noise tuning guidance with new controls

**Checkpoint**: Controller resists background noise, exposes health endpoints, and documentation explains recalibration.

---

## Phase 5: User Story 3 – Continuous Dialog Session (Priority: P3)

**Goal**: Support follow-up questions and voice-only toggling via “开启对话/关闭对话”; ensure context continuity and user feedback.

**Independent Test**: After a successful answer, say “关闭对话” to pause, then “开启对话” followed by a follow-up question referencing prior answer; verify command utterances don’t hit LLM, follow-up retains context, and terminal shows mode changes.

### Tests
- [ ] T022 [P] [US3] Add command-phrase parsing unit tests (`tests/unit/test_handsfree_commands.py`) covering synonyms, spacing, and cooldown
- [ ] T023 [P] [US3] Integration test for continuous multi-turn session with auto-resume (`tests/integration/test_handsfree_continuous.py`)

### Implementation
- [ ] T024 [US3] Implement normalized command phrase matching + cooldown handling inside `services/handsfree_controller.py`
- [ ] T025 [US3] Update `services/voice_assistant.py` to treat command DialogueTurns as mode toggles (no LLM call, no conversation history append)
- [ ] T026 [US3] Ensure conversation context continuity + optional “reset” phrase bridging with `services/conversation_manager.py`
- [ ] T027 [US3] Provide textual/audio feedback for mode changes in `lib/display.py` / `drivers/audio_player.py` (short beep optional)
- [ ] T028 [US3] Document runtime voice commands and exit flows in `README.md` + `docs/quickstart.md`

**Checkpoint**: Voice-only toggling works, follow-up queries keep context, and command utterances never reach LLM logs.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [ ] T029 [P] Harden logging/metrics by adding hands-free section to `docs/tts_streaming_optimization.md`
- [ ] T030 Refactor duplicated wake/handfree branching in `services/voice_assistant.py` to maintain ≤300-line modules
- [ ] T031 [P] Expand unit coverage (mypy type hints + pylint fixes) for new modules in `tests/unit/`
- [ ] T032 Run end-to-end validation following `specs/001-handsfree-dialog/quickstart.md`, capture results in `logs/conversations.json`
- [ ] T033 Final QA: verify `/handsfree/status` data via curl and document sample output in `docs/SSH_USAGE.md`

---

## Dependencies & Execution Order

1. **Setup (Phase 1)** → enables shared docs/config for all later tasks.
2. **Foundational (Phase 2)** → must finish before any user story begins (config + data models + calibration/logging).
3. **User Stories**:
   - **US1 (P1)** depends on Phase 2 only.
   - **US2 (P2)** depends on Phase 2 + completion of US1 controller core (T011–T015).
   - **US3 (P3)** depends on Phase 2 + controller integration from US1 and suppression metrics from US2 (for shared state handling).
4. **Polish** waits until desired stories (at least US1 for MVP) are complete.

## Parallel Execution Examples

- After Phase 2, T009/T010 (US1 tests) can run in parallel with T011 (controller implementation) because they touch different files.
- Within US2, T016 (unit suppression test) and T017 (contract test) can run concurrently while T018 handles controller changes.
- US3 tasks T024 (command parsing) and T026 (conversation manager tweaks) can proceed simultaneously once controller state machine is in place.

## Implementation Strategy

1. **MVP (US1 only)**: Complete Phases 1–3, ensuring hands-free detection + single-turn conversation works. This satisfies the primary requirement and can be demoed immediately.
2. **Incremental Enhancements**:
   - Layer US2 to stabilize performance in noisy environments and expose health/calibration APIs.
   - Add US3 to deliver continuous sessions and voice-only mode control.
3. **Parallelization**: If multiple developers are available, split by user story after Phase 2; tests marked [P] help avoid file contention.
4. **Quality Gates**: Each phase completes with its checkpoint tests; do not proceed until preceding checkpoints pass to maintain independently testable slices.
