# Tasks: TTS 语音播放功能

**Input**: Design documents from `/specs/002-tts-playback/`
**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/ ✅

**Tests**: Test tasks included as this is core functionality requiring validation

**Organization**: Tasks organized by user story to enable independent implementation and testing

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3, US4)
- Include exact file paths in descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and dependency installation

- [X] T001 Install TTS dependencies: `pip install edge-tts==6.1.10 pydub==0.25.1 pygame==2.5.2`
- [X] T002 [P] Create TTS cache directory: `mkdir -p /tmp/tts_cache`
- [X] T003 [P] Update config/.env with TTS configuration parameters (TTS_ENGINE, TTS_VOICE, TTS_SPEED, TTS_VOLUME, TTS_CACHE_DIR, etc.)
- [X] T004 Verify Bluetooth audio device available: `pactl list short sinks | grep bluez`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story implementation

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T005 Update src/lib/config.py to add TTSConfig dataclass with validation (TTS_ENGINE, TTS_VOICE, TTS_SPEED in [0.5,2.0], TTS_VOLUME in [0.0,1.0])
- [X] T006 [P] Create src/lib/text_preprocessor.py with TextPreprocessor class (normalize_numbers, optimize_punctuation, segment_long_text methods)
- [X] T007 [P] Create src/lib/audio_utils.py with audio format conversion utilities (convert_format, adjust_volume functions)
- [X] T008 [P] Create unit test tests/unit/test_text_preprocessor.py with test cases for number normalization and text segmentation
- [X] T009 Verify foundational modules load correctly: `python -c "from src.lib.config import TTSConfig; from src.lib.text_preprocessor import TextPreprocessor"`

**Checkpoint**: Foundation ready - user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - Basic TTS Playback (Priority: P1) 🎯 MVP

**Goal**: 语音助手能够将LLM响应转换为语音并通过蓝牙音箱播放

**Independent Test**: 运行语音助手,说"豆包"唤醒,提问"你好",听到蓝牙音箱播放回复

### Implementation for User Story 1

- [X] T010 [P] [US1] Create src/drivers/audio_player.py implementing AudioPlayer abstract interface from contracts/audio_player.py (PygameAudioPlayer class with load, play, stop, set_volume methods)
- [X] T011 [P] [US1] Create src/services/edge_tts_engine.py implementing TTSEngine abstract interface from contracts/tts_engine.py (EdgeTTSEngine class with convert, convert_stream, list_voices methods)
- [X] T012 [US1] Create src/services/tts_service.py orchestrating TTS conversion and playback (TTSService class with speak method, integrates TTSEngine + AudioPlayer)
- [X] T013 [US1] Implement TTSCache in src/services/tts_service.py for caching converted audio (cache_key generation, file storage in /tmp/tts_cache/, LRU eviction)
- [X] T014 [US1] Modify src/services/voice_assistant.py to integrate TTS after LLM response (add _speak_response method, call after show_llm_response)
- [X] T015 [US1] Add logging for TTS operations in all modules (conversion start/complete/fail, playback state, cache hits/misses)
- [X] T016 [P] [US1] Create unit test tests/unit/test_audio_player.py testing pygame audio player with mock audio files
- [X] T017 [P] [US1] Create unit test tests/unit/test_tts_engines.py testing Edge-TTS engine with mocked edge_tts library
- [X] T018 [US1] Create integration test tests/integration/test_tts_flow.py testing full TTS flow (text → conversion → playback)

**Checkpoint**: Basic TTS working - can speak LLM responses through Bluetooth speaker

---

## Phase 4: User Story 2 - Interruption Handling (Priority: P2)

**Goal**: 用户可以在TTS播放过程中说唤醒词来中断当前播放

**Independent Test**: 开始播放长回复时说"豆包",播放立即停止并重新监听

### Implementation for User Story 2

- [ ] T019 [US2] Add interruption support to src/drivers/audio_player.py (add stop_event threading.Event, modify play to check event in loop)
- [ ] T020 [US2] Add interrupt method to src/services/tts_service.py (set stop_event, call audio_player.stop())
- [ ] T021 [US2] Modify src/services/voice_assistant.py to connect wake word detection to TTS interruption (call tts_service.interrupt() in _on_wake_word_detected when TTS is playing)
- [ ] T022 [US2] Add PlaybackState tracking to src/services/tts_service.py (IDLE, CONVERTING, PLAYING, INTERRUPTED states from data-model.md)
- [ ] T023 [US2] Add interrupt response time logging (<200ms target from plan.md)
- [ ] T024 [US2] Update integration test tests/integration/test_tts_flow.py to test interruption scenario

**Checkpoint**: TTS interruption working - wake word stops playback within 200ms

---

## Phase 5: User Story 3 - Audio Configuration (Priority: P3)

**Goal**: 用户可以配置TTS语音、语速、音量等参数

**Independent Test**: 修改.env中TTS_VOICE/TTS_SPEED/TTS_VOLUME,重启助手,听到配置生效

### Implementation for User Story 3

- [ ] T025 [P] [US3] Extend src/lib/config.py TTSConfig with default value support and runtime reload capability
- [ ] T026 [US3] Modify src/services/edge_tts_engine.py to use config for voice, speed, volume parameters (convert speed to Edge-TTS rate format: `+/-X%`)
- [ ] T027 [US3] Add voice validation in src/services/edge_tts_engine.py (check voice exists in list_voices before use)
- [ ] T028 [US3] Modify src/drivers/audio_player.py to apply volume from config during initialization
- [ ] T029 [P] [US3] Add unit test in tests/unit/test_tts_engines.py for config parameter handling
- [ ] T030 [US3] Manual test: Change TTS_VOICE to zh-CN-YunxiNeural (male voice) and verify playback

**Checkpoint**: Audio configuration working - voice/speed/volume adjustable via .env

---

## Phase 6: User Story 4 - Fallback TTS Engine (Priority: P4)

**Goal**: 当Edge-TTS不可用(无网络)时自动切换到Piper-TTS本地引擎

**Independent Test**: 断开网络,运行语音助手,仍能听到TTS播放(使用本地引擎)

### Implementation for User Story 4

- [ ] T031 [P] [US4] Install optional Piper-TTS dependency: `pip install piper-tts==1.2.0`
- [ ] T032 [P] [US4] Create src/services/piper_tts_engine.py implementing TTSEngine interface (PiperTTSEngine class with local model loading)
- [ ] T033 [US4] Add engine availability check in src/services/tts_service.py (call is_available() before using engine)
- [ ] T034 [US4] Implement fallback chain in src/services/tts_service.py (try Edge-TTS → on NetworkError try Piper → on fail log error)
- [ ] T035 [US4] Add TTS_FALLBACK_ENGINE config parameter handling in src/lib/config.py
- [ ] T036 [P] [US4] Add unit test in tests/unit/test_tts_engines.py for Piper engine with mock ONNX model
- [ ] T037 [US4] Update integration test tests/integration/test_tts_flow.py to test fallback scenario (mock Edge-TTS failure)
- [ ] T038 [US4] Manual test: Disable network and verify Piper-TTS activates automatically

**Checkpoint**: Fallback engine working - TTS functions offline with local Piper engine

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [ ] T039 [P] Add comprehensive docstrings to all TTS modules (Google style, include examples)
- [ ] T040 [P] Run pylint on all new modules and achieve score ≥8.0/10
- [ ] T041 [P] Format all code with black: `black src/drivers/audio_player.py src/services/tts_*.py src/lib/text_preprocessor.py`
- [ ] T042 Add type hints to all function signatures and run mypy validation
- [ ] T043 [P] Update README.md with TTS feature documentation and usage examples
- [ ] T044 Create cache cleanup script: `.specify/scripts/bash/cleanup-tts-cache.sh` (delete files older than 7 days, enforce 50MB limit)
- [ ] T045 Performance profiling: Measure actual TTS conversion time and playback latency, compare against targets (<3s, <500ms)
- [ ] T046 [P] Create tests/integration/test_voice_loop.py for full end-to-end voice interaction (wake → record → transcribe → LLM → TTS → playback)
- [ ] T047 Run quickstart.md validation: Follow all steps and verify setup works on fresh system
- [ ] T048 Update specs/002-tts-playback/spec.md with actual user stories and success criteria based on implementation

---

## Dependencies & Execution Order

### Phase Dependencies

```
Phase 1 (Setup)
    ↓
Phase 2 (Foundational) ← BLOCKS ALL USER STORIES
    ↓
Phase 3-6 (User Stories) ← Can proceed in parallel after Phase 2
    ↓
Phase 7 (Polish)
```

- **Setup (Phase 1)**: No dependencies - start immediately ✅
- **Foundational (Phase 2)**: Depends on Setup - BLOCKS all user stories ⚠️
- **User Stories (Phase 3-6)**: All depend on Foundational completion
  - **US1 (P1)**: Independent - MVP core functionality 🎯
  - **US2 (P2)**: Depends on US1 (modifies audio_player and tts_service)
  - **US3 (P3)**: Depends on US1 (extends configuration)
  - **US4 (P4)**: Independent of US2/US3 (can run parallel after US1)
- **Polish (Phase 7)**: Depends on desired user stories completion

### User Story Dependencies

```
                    Foundational (Phase 2)
                           ↓
                    US1: Basic TTS (P1) 🎯 MVP
                    /        |        \
                   /         |         \
         US2: Interrupt   US3: Config   US4: Fallback
            (P2)            (P3)           (P4)
              ↓               ↓              ↓
                    Polish (Phase 7)
```

- **US1**: Core MVP - Must complete first
- **US2**: Extends US1 audio player and service - Sequential after US1
- **US3**: Extends US1 config - Sequential after US1
- **US4**: Independent engine - Parallel with US2/US3 after US1

### Within Each User Story

- **Tests** (if included): Tests can be written in parallel with implementation
- **Modules** marked [P]: Can be developed in parallel (different files)
- **Integration points**: Must wait for dependencies (e.g., tts_service needs audio_player + edge_tts_engine)

### Parallel Opportunities

**Phase 1 (Setup)**: T002, T003 can run in parallel

**Phase 2 (Foundational)**: T006, T007, T008 can run in parallel

**Phase 3 (US1)**:
```bash
# Parallel batch 1:
T010 [US1] Create audio_player.py
T011 [US1] Create edge_tts_engine.py

# Then sequential:
T012 [US1] Create tts_service.py (needs T010 + T011)
T013 [US1] Implement TTSCache
T014 [US1] Modify voice_assistant.py

# Parallel batch 2:
T016 [US1] Unit test audio_player
T017 [US1] Unit test tts_engines
T018 [US1] Integration test tts_flow
```

**Phase 7 (Polish)**: T039, T040, T041, T043, T044, T046 can run in parallel

---

## Parallel Example: User Story 1 Core Implementation

```bash
# Launch these together (different files, no dependencies):
T010: Create src/drivers/audio_player.py
T011: Create src/services/edge_tts_engine.py

# Wait for above to complete, then:
T012: Create src/services/tts_service.py (uses T010 + T011)

# Launch tests in parallel:
T016: Unit test audio_player
T017: Unit test tts_engines  
T018: Integration test tts_flow
```

---

## Implementation Strategy

### 🎯 MVP First (User Story 1 Only)

**Minimum Viable Product - Delivers core value**

1. ✅ Complete Phase 1: Setup (T001-T004)
2. ✅ Complete Phase 2: Foundational (T005-T009) - **CRITICAL BLOCKER**
3. ✅ Complete Phase 3: User Story 1 (T010-T018)
4. **STOP and VALIDATE**: Test basic TTS playback end-to-end
5. Deploy/demo if ready - **Voice assistant can now speak!** 🎤

**MVP Scope**: ~18 tasks, ~3-5 days of focused work

### Incremental Delivery

Each user story adds independent value:

1. **Foundation** (Phase 1-2) → Infrastructure ready ✅
2. **+US1** (Phase 3) → Basic TTS working 🎯 **MVP READY**
3. **+US2** (Phase 4) → Interruption support added
4. **+US3** (Phase 5) → Configurable voice/speed/volume
5. **+US4** (Phase 6) → Offline capability with fallback
6. **Polish** (Phase 7) → Production-ready quality

### Parallel Team Strategy

With 3 developers after Foundational phase completes:

- **Developer A**: US1 (T010-T018) - Priority 1, blocks others
- **Developer B**: US3 (T025-T030) - Can start after US1 core (T010-T012)
- **Developer C**: US4 (T031-T038) - Can start after US1 core (T010-T012)
- **All**: US2 (T019-T024) - Quick iteration after US1, requires coordination

---

## Task Summary

- **Total Tasks**: 48
- **MVP Tasks (Setup + Foundation + US1)**: 18 tasks
- **Parallel Opportunities**: 12 tasks marked [P]
- **Test Tasks**: 7 dedicated test tasks
- **Integration Points**: voice_assistant.py (T014, T021)

---

## Success Metrics (from plan.md)

Track these metrics during implementation:

| Metric | Target | Task |
|--------|--------|------|
| TTS Conversion Time | <3s for 100 chars | T045 profiling |
| Playback Start Latency | <500ms | T045 profiling |
| Interrupt Response | <200ms | T023 logging |
| CPU Usage During Playback | <30% | T045 profiling |
| Cache Hit Rate | >70% after 24h | T015 logging |

---

## Notes

- **[P] marker**: Tasks that operate on different files with no dependencies
- **[Story] label**: Maps task to specific user story for traceability
- **File paths**: All paths absolute from repository root
- **Constitution compliance**: All tasks follow modular architecture, hardware abstraction, observability principles
- **Testing strategy**: Unit tests for components, integration tests for flows
- **Cache management**: 7-day retention, 50MB limit enforced by cleanup script (T044)
- **Bluetooth audio**: Ensure `pactl load-module module-bluetooth-discover` before testing

---

## Quick Reference

**Start here**: T001 (install dependencies)
**MVP completion**: After T018 (US1 complete)
**Full feature**: After T038 (all user stories)
**Production ready**: After T048 (polish complete)

**Validation checkpoints**:
- After T009: Foundation modules import successfully
- After T018: Basic TTS playback works end-to-end
- After T024: Interruption works within 200ms
- After T030: Voice/speed/volume configuration works
- After T038: Fallback to offline engine works
- After T047: Quickstart guide validated on fresh system
