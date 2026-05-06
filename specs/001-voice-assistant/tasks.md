# Tasks: Voice Assistant (豆包)

**Input**: Design documents from `/specs/001-voice-assistant/`
**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/ ✅

**Tests**: Tests are NOT requested in the specification - focusing on implementation only.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `- [ ] [ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3)
- All paths use single project structure (src/, tests/ at root)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [ ] T001 Create directory structure: src/drivers/, src/services/, src/lib/, tests/unit/, tests/integration/, logs/audio/, models/, config/
- [ ] T002 Initialize Python project with pyproject.toml (black, pylint, mypy config, line-length=100)
- [ ] T003 [P] Create requirements.txt with dependencies: sounddevice, numpy, pvporcupine, openai, python-dotenv, pytest, pytest-asyncio
- [ ] T004 [P] Create .gitignore (Python, logs/, models/, .env, audio files)
- [ ] T005 [P] Copy specs/001-voice-assistant/.env.example to config/.env.example
- [ ] T006 Create README.md with project overview, quickstart link, and constitution reference

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story implementation

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [ ] T007 [P] Implement config loader in src/lib/config.py (load .env, validate required fields, provide AssistantConfig dataclass)
- [ ] T008 [P] Implement logger in src/lib/logger.py (structured JSON + text logging, rotation at 10MB, module-level loggers)
- [ ] T009 [P] Create custom exceptions in src/lib/exceptions.py (AudioDeviceError, RecognitionError, LLMError, WakeWordError)
- [ ] T010 [P] Implement audio utilities in src/lib/audio_utils.py (WAV file save/load, format conversion, silence detection helpers)
- [ ] T011 Create data model classes in src/lib/data_models.py (WakeWordEvent, AudioRecording, TranscriptionResult, Message, Conversation, VoiceInteraction, ConversationLog, AssistantConfig dataclasses with validation)

**Checkpoint**: Foundation ready - user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - Basic Voice Interaction (Priority: P1) 🎯 MVP

**Goal**: Implement complete voice interaction flow: wake word "豆包" → record audio → transcribe → call DeepSeek API → display in terminal → log to file

**Independent Test**: Run assistant, say "豆包", ask "今天天气怎么样", verify terminal shows transcription and LLM response, check logs/conversations.json has entry

### Hardware Abstraction Layer (Drivers)

- [ ] T012 [P] [US1] Implement AudioRecorder interface in src/drivers/audio_recorder.py (SoundDeviceRecorder class using sounddevice, context manager, start/stop recording, record(duration), save to WAV)
- [ ] T013 [P] [US1] Implement MockAudioRecorder in src/drivers/mock_audio_recorder.py (returns fake audio data for testing)
- [ ] T014 [P] [US1] Implement WakeWordDetector interface in src/drivers/wake_word_detector.py (PorcupineDetector class, initialize with keyword "豆包", start(callback), stop(), sensitivity control)
- [ ] T015 [P] [US1] Implement MockWakeWordDetector in src/drivers/mock_wake_word_detector.py (simulates wake word detection every 5 seconds)

### Speech Recognition Service

- [ ] T016 [US1] Implement WhisperCppRecognizer in src/services/speech_recognition.py (subprocess call to whisper.cpp main binary, transcribe audio file, parse output, return TranscriptionResult, handle timeouts and errors)

### LLM Client Service

- [ ] T017 [US1] Implement DeepSeekClient in src/services/llm_client.py (OpenAI-compatible client using openai library, chat() method with Message list, retry logic max 3 times, token counting, return LLMResponse)

### Conversation Manager Service

- [ ] T018 [US1] Implement InMemoryConversationManager in src/services/conversation_manager.py (create_conversation, add_message, get_messages_for_llm with sliding window, save_to_disk as JSON, single conversation mode for MVP)

### Core Voice Assistant Orchestrator

- [ ] T019 [US1] Implement VoiceAssistant class in src/services/voice_assistant.py (initialize all components, main_loop: wait for wake word → record audio → transcribe → call LLM → display result → log, handle errors gracefully, cleanup resources)

### Terminal Display

- [ ] T020 [US1] Add terminal display helpers in src/lib/display.py (print_status with colored output, show_wake_detected, show_transcription, show_llm_response, show_error, UTF-8 support)

### Logging Integration

- [ ] T021 [US1] Implement conversation logger in src/lib/conversation_logger.py (save ConversationLog to JSON Lines format in logs/conversations.json, append-only, structured format)

### Main Entry Point

- [ ] T022 [US1] Create main entry point in src/main.py (parse command args, load config, initialize VoiceAssistant, run main loop, handle SIGINT/SIGTERM gracefully, resource cleanup)

### Configuration Files

- [ ] T023 [US1] Create .env file in config/.env with DeepSeek API key, whisper.cpp paths, Porcupine access key and model path, audio device settings, log paths (from quickstart.md)

**Checkpoint**: User Story 1 complete - full voice interaction working end-to-end

---

## Phase 4: User Story 2 - Conversation History (Priority: P2)

**Goal**: Support multi-turn conversations with context awareness (up to 10 rounds)

**Independent Test**: Ask "Python是什么", then ask "它有哪些特点", verify LLM understands "它" refers to Python

### Conversation Context Enhancement

- [ ] T024 [US2] Enhance ConversationManager in src/services/conversation_manager.py (trim_history() auto-triggered when exceeds 10 rounds, get_api_messages() includes system prompt + last 10 rounds, update_conversation() with timestamp)

### Conversation Persistence

- [ ] T025 [US2] Add conversation ID tracking to VoiceAssistant in src/services/voice_assistant.py (create single persistent conversation on startup, reuse for all interactions, maintain conversation context across multiple wake events)

### Context Display

- [ ] T026 [US2] Add context display to terminal in src/lib/display.py (show_conversation_summary: display round count and last update time, show_context_trimmed: notify when history trimmed)

### Conversation Commands

- [ ] T027 [US2] Add command detection in src/services/voice_assistant.py (detect "清空历史"/"新对话" commands in transcribed text, call conversation.clear_history(), display confirmation)

**Checkpoint**: User Story 2 complete - multi-turn conversations working with context awareness

---

## Phase 5: User Story 3 - Error Handling & Recovery (Priority: P3)

**Goal**: Gracefully handle errors (network failure, API timeout, device unavailable) with clear terminal feedback

**Independent Test**: Disconnect network, trigger interaction, verify terminal shows "❌ 网络连接失败" and returns to waiting state without crashing

### Network Error Handling

- [ ] T028 [P] [US3] Add network check in src/lib/utils.py (test_internet_connection() using ping or HTTP request to public DNS)
- [ ] T029 [US3] Add pre-flight network check in src/services/llm_client.py (test_connection() before chat(), raise ConnectionError with user-friendly message)
- [ ] T030 [US3] Wrap LLM calls with network error handling in src/services/voice_assistant.py (catch ConnectionError, TimeoutError, display "❌ 网络连接失败，请检查网络", return to waiting state)

### Audio Device Error Handling

- [ ] T031 [US3] Add device availability check in src/drivers/audio_recorder.py (list_audio_devices(), validate device index on init, raise AudioDeviceError with device name)
- [ ] T032 [US3] Add graceful fallback in src/services/voice_assistant.py (catch AudioDeviceError on initialization, display "❌ 麦克风未检测到，请检查硬件", exit gracefully with code 1)

### API Error Handling

- [ ] T033 [US3] Add comprehensive error handling in src/services/llm_client.py (handle RateLimitError, AuthenticationError, APIError, retry with exponential backoff, max 3 attempts)
- [ ] T034 [US3] Add error display for API failures in src/services/voice_assistant.py (catch LLMError, display specific message: rate limit → "请稍后重试", auth → "API密钥无效", generic → "服务暂时不可用")

### Speech Recognition Error Handling

- [ ] T035 [US3] Add recognition validation in src/services/speech_recognition.py (detect empty transcription, confidence too low, audio too short <1s, raise RecognitionError)
- [ ] T036 [US3] Add recognition error handling in src/services/voice_assistant.py (catch RecognitionError, display "❌ 没听清楚，请再说一次", return to waiting state, log error details)

### Wake Word Error Handling

- [ ] T037 [US3] Add Porcupine initialization error handling in src/drivers/wake_word_detector.py (catch invalid access key, model file not found, raise WakeWordError with specific message)
- [ ] T038 [US3] Add wake word error handling in src/services/voice_assistant.py (catch WakeWordError on init, display detailed error message, suggest checking Porcupine config)

### Error Recovery Logic

- [ ] T039 [US3] Implement auto-recovery in src/services/voice_assistant.py (on recoverable errors: return to waiting state, on fatal errors: cleanup and exit gracefully, all errors logged with full context)

### Error Logging Enhancement

- [ ] T040 [US3] Add error tracking in src/lib/logger.py (log_error() with exception traceback, context dict, error categorization: recoverable vs fatal)
- [ ] T041 [US3] Add error statistics to conversation log in src/lib/conversation_logger.py (track error count, error types, last error time in metadata)

**Checkpoint**: User Story 3 complete - robust error handling across all failure modes

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Code quality, documentation, and validation improvements

- [ ] T042 [P] Add comprehensive docstrings to all public classes and methods (Google style, include examples)
- [ ] T043 Run pylint on all source files, fix issues to achieve ≥8.0/10 score
- [ ] T044 Run black formatter on all Python files with line-length=100
- [ ] T045 Run mypy type checker, add missing type hints, resolve all errors
- [ ] T046 [P] Create installation script in scripts/install.sh (install system dependencies, compile whisper.cpp, download base model, setup Python venv, install requirements)
- [ ] T047 [P] Create systemd service file in scripts/assistant.service (auto-start on boot, restart on failure, log to journalctl)
- [ ] T048 [P] Add performance monitoring in src/lib/metrics.py (track wake detection latency, transcription time, LLM latency, memory usage, log to separate file)
- [ ] T049 Update README.md with architecture diagram, usage examples, troubleshooting section
- [ ] T050 Validate quickstart.md instructions (test on fresh Raspberry Pi, update any outdated steps)
- [ ] T051 Add CHANGELOG.md documenting all features, user stories implemented, known issues

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies - start immediately
- **Phase 2 (Foundational)**: Depends on Phase 1 completion - BLOCKS all user stories
- **Phase 3 (US1)**: Depends on Phase 2 completion - MVP functionality
- **Phase 4 (US2)**: Depends on Phase 3 completion - builds on US1
- **Phase 5 (US3)**: Depends on Phase 3 completion - can run parallel with US2 if desired
- **Phase 6 (Polish)**: Depends on all desired user stories

### User Story Dependencies

```
Phase 2 (Foundational) ✅
    ├── Phase 3 (US1: Basic Voice Interaction) ← MVP START HERE
    │       ├── Phase 4 (US2: Conversation History)
    │       └── Phase 5 (US3: Error Handling)
    └── Phase 6 (Polish)
```

- **US1 (P1)**: No dependencies on other stories - can start after Phase 2
- **US2 (P2)**: Depends on US1 (extends ConversationManager and VoiceAssistant)
- **US3 (P3)**: Depends on US1 (adds error handling to existing components), can be parallel with US2

### Within Each User Story

**US1 (Basic Voice Interaction)**:
1. T012-T015 (Drivers) can run in parallel [P]
2. T016 (Speech Recognition) independent
3. T017 (LLM Client) independent
4. T018 (Conversation Manager) independent
5. T016, T017, T018 can all run in parallel after Phase 2
6. T019 (Voice Assistant) depends on T012-T018
7. T020-T023 (Display, Logging, Main) depend on T019

**US2 (Conversation History)**:
1. T024 (Conversation enhancement) first
2. T025-T027 depend on T024

**US3 (Error Handling)**:
1. T028, T031, T037 (error checks) can run in parallel [P]
2. T029-T038 (error handlers) depend on corresponding check tasks
3. T039-T041 (recovery & logging) run after handlers

### Parallel Opportunities

**Phase 1 (Setup)**: T003, T004, T005 can run in parallel

**Phase 2 (Foundational)**: T007, T008, T009, T010 can all run in parallel

**Phase 3 (US1)**: 
- Parallel batch 1: T012, T013, T014, T015 (all drivers)
- Parallel batch 2: T016, T017, T018 (all services after drivers)
- Parallel batch 3: T020, T021 (display and logging after T019)

**Phase 5 (US3)**:
- Parallel batch 1: T028, T031, T037 (all error checks)
- Parallel batch 2: T029, T032, T034, T036, T038 (all error handlers)

---

## Parallel Example: User Story 1 Core Services

```bash
# After drivers complete (T012-T015), launch all core services together:
Task T016: "Implement WhisperCppRecognizer in src/services/speech_recognition.py"
Task T017: "Implement DeepSeekClient in src/services/llm_client.py"
Task T018: "Implement InMemoryConversationManager in src/services/conversation_manager.py"

# After Voice Assistant complete (T019), launch display and logging together:
Task T020: "Add terminal display helpers in src/lib/display.py"
Task T021: "Implement conversation logger in src/lib/conversation_logger.py"
```

---

## Implementation Strategy

### MVP First (Recommended - User Story 1 Only)

1. ✅ Complete Phase 1: Setup (T001-T006)
2. ✅ Complete Phase 2: Foundational (T007-T011) - CRITICAL BLOCKER
3. 🎯 Complete Phase 3: User Story 1 (T012-T023) - FULL MVP
4. **STOP and VALIDATE**: Test complete voice interaction flow
5. Deploy to Raspberry Pi and demo "豆包" assistant
6. Gather feedback before continuing

**Deliverable**: Fully functional voice assistant with wake word, transcription, LLM response, terminal display, and logging.

### Incremental Delivery (Full Feature Set)

1. Complete Setup + Foundational (T001-T011) → Foundation ready
2. Add US1 (T012-T023) → Test independently → **Deploy MVP** 🎯
3. Add US2 (T024-T027) → Test multi-turn context → Deploy v1.1
4. Add US3 (T028-T041) → Test error scenarios → Deploy v1.2
5. Polish (T042-T051) → Code quality and docs → Deploy v1.3

### Parallel Team Strategy (If Multiple Developers)

After Phase 2 (Foundational) completes:
- **Developer A**: US1 - Basic Voice Interaction (T012-T023)
- **Developer B**: Can assist with US1 parallel tasks (T012-T015, then T016-T018)

After US1 complete:
- **Developer A**: US2 - Conversation History (T024-T027)
- **Developer B**: US3 - Error Handling (T028-T041)

Both streams can merge independently into main.

---

## Total Task Count

- **Phase 1 (Setup)**: 6 tasks
- **Phase 2 (Foundational)**: 5 tasks (BLOCKING)
- **Phase 3 (US1 - MVP)**: 12 tasks 🎯
- **Phase 4 (US2)**: 4 tasks
- **Phase 5 (US3)**: 14 tasks
- **Phase 6 (Polish)**: 10 tasks

**Total**: 51 tasks

**MVP Scope**: 23 tasks (Phase 1 + Phase 2 + Phase 3)

---

## Validation Checklist

- [ ] All tasks follow checklist format: `- [ ] [ID] [P?] [Story] Description with file path` ✅
- [ ] Each user story has story label [US1], [US2], [US3] ✅
- [ ] Setup and Foundational phases have NO story labels ✅
- [ ] All tasks include exact file paths ✅
- [ ] Tasks organized by user story priority (P1, P2, P3) ✅
- [ ] Each user story has goal and independent test criteria ✅
- [ ] MVP clearly marked (User Story 1 only) ✅
- [ ] Dependencies section shows execution order ✅
- [ ] Parallel opportunities identified with [P] marker ✅
- [ ] Tests NOT included (per specification - not requested) ✅

---

## Notes

- Constitution compliance: All tasks respect ≤30 lines/function, ≤300 lines/file limits
- File naming: snake_case for Python files per PEP 8
- Hardware abstraction: Mock implementations for all hardware dependencies
- Resource management: All drivers use context managers (__enter__/__exit__)
- Error handling: Custom exceptions with clear messages
- Logging: Structured JSON + text dual format
- Config: External via .env, no hardcoded values
- MVP is US1 only - delivers complete value independently
- US2 and US3 are enhancements, not required for basic functionality
- Commit after each logical task group (e.g., all drivers, all services)
- Test on real Raspberry Pi hardware after US1 complete
