# Implementation Plan: TTS 语音播放功能

**Branch**: `002-tts-playback` | **Date**: 2025-11-27 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/002-tts-playback/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command. See `.specify/templates/commands/plan.md` for the execution workflow.

## Summary

实现TTS(文本转语音)功能,让语音助手能够通过蓝牙音箱播放语音回复。主要技术路线:
- **Primary TTS Engine**: Edge-TTS (云端,免费,支持多种高质量中文语音)
- **Fallback Engine**: PiperTTS (本地,离线,隐私保护)
- **Audio Playback**: pygame mixer (跨平台,蓝牙兼容性好)
- **Text Processing**: 预处理模块处理特殊字符、数字转换、标点优化

## Technical Context

<!--
  ACTION REQUIRED: Replace the content in this section with the technical details
  for the project. The structure here is presented in advisory capacity to guide
  the iteration process.
-->

**Language/Version**: Python 3.11+  
**Primary Dependencies**: edge-tts 6.1+, pydub 0.25+, pygame 2.5+, (optional: piper-tts for offline)  
**Storage**: TTS cache in /tmp/tts_cache/ (temporary audio files), config in .env  
**Testing**: pytest for unit/integration tests, mock TTS engine for offline testing  
**Target Platform**: Raspberry Pi 4/5 (Linux ARM), Bluetooth audio output
**Project Type**: single (CLI-based voice assistant)  
**Performance Goals**: <3s TTS conversion, <500ms playback start latency, real-time audio streaming  
**Constraints**: CPU <30% during playback, disk cache <50MB, support interruption within 200ms  
**Scale/Scope**: Single-user voice assistant, ~100-500 word responses, 24/7 operation capability

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- ✅ **Modular Architecture**: TTS功能分为audio_player(驱动层)、tts_engine(引擎抽象)、tts_service(业务层),各模块独立可测
- ✅ **Code Elegance**: 每个类单一职责,AudioPlayer只管播放,TTSEngine只管转换,TTSService协调流程
- ✅ **Reusability**: AudioPlayer可复用于其他音频场景,TTSEngine接口支持多引擎切换,文本预处理器独立可复用
- ✅ **Hardware Abstraction**: 音频设备通过AudioPlayer抽象,支持Mock实现以便无硬件测试
- ✅ **Observability**: 各模块使用logging记录关键操作(转换开始/完成/失败、播放状态、设备事件)
- ✅ **File Organization**: 遵循现有src/drivers、src/services、src/lib结构
- ✅ **Performance**: 异步TTS转换不阻塞主线程,音频流式播放减少延迟

**Gate Status**: ✅ PASSED - 所有原则满足,无需记录违规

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
│   ├── audio_player.py          # NEW: 音频播放硬件抽象(支持蓝牙/本地设备)
│   ├── microphone.py            # EXISTING: 麦克风驱动
│   └── led_controller.py        # EXISTING: LED指示灯驱动
├── services/
│   ├── tts_service.py           # NEW: TTS服务编排层(协调引擎+播放器)
│   ├── edge_tts_engine.py       # NEW: Edge-TTS引擎实现
│   ├── piper_tts_engine.py      # NEW: Piper-TTS引擎实现(可选)
│   ├── voice_assistant.py       # MODIFIED: 集成TTS到主流程
│   ├── wake_word_service.py     # EXISTING: 唤醒词服务
│   └── speech_recognition_service.py # EXISTING: 语音识别服务
└── lib/
    ├── text_preprocessor.py     # NEW: 文本预处理工具(数字转换、标点优化)
    ├── audio_utils.py           # NEW: 音频处理工具(格式转换、音量调节)
    └── config.py                # MODIFIED: 添加TTS配置项

tests/
├── integration/
│   ├── test_tts_flow.py         # NEW: TTS完整流程测试
│   └── test_voice_loop.py       # MODIFIED: 包含TTS的端到端测试
└── unit/
    ├── test_audio_player.py     # NEW: AudioPlayer单元测试
    ├── test_tts_engines.py      # NEW: TTS引擎测试(使用mock)
    └── test_text_preprocessor.py # NEW: 文本预处理测试
```

**Structure Decision**: 采用现有Single Project结构,扩展src/drivers和src/services。
- **drivers/audio_player.py**: 新增音频播放驱动,遵循硬件抽象原则
- **services/tts_*.py**: 新增TTS引擎和服务层,保持模块化
- **lib/**: 新增文本处理和音频工具,确保可复用性
- **Integration Point**: voice_assistant.py修改最小化,仅增加TTS调用

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

No violations - all constitution principles satisfied.

---

## Phase Completion Status

### ✅ Phase 0: Outline & Research (COMPLETE)
- ✅ `research.md` created with all technical decisions documented
- ✅ TTS engine selection resolved (Edge-TTS primary, Piper fallback)
- ✅ Audio playback strategy decided (pygame mixer)
- ✅ Text preprocessing requirements defined
- ✅ Performance targets established (<3s conversion, <500ms latency)
- ✅ Error handling patterns documented

### ✅ Phase 1: Design & Contracts (COMPLETE)
- ✅ `data-model.md` created with 6 entities (TTSRequest, AudioData, PlaybackState, TTSCache, TTSConfig, TextSegment)
- ✅ `contracts/tts_engine.py` - TTSEngine abstract interface with 5 methods
- ✅ `contracts/audio_player.py` - AudioPlayer abstract interface with 11 methods
- ✅ `quickstart.md` - Developer setup guide with 10 sections
- ✅ Agent context updated (copilot-instructions.md) with new dependencies

### ✅ Phase 2: Tasks Generation (COMPLETE)
- ✅ `tasks.md` created with 48 tasks organized by 4 user stories
- ✅ MVP scope defined (18 tasks: Setup + Foundation + US1)
- ✅ Dependencies and parallel opportunities documented
- ✅ Success metrics defined for implementation tracking

### 🔄 Phase 3: Implementation (IN PROGRESS)
- ⏳ Execute tasks following tasks.md breakdown
- ⏳ Implement modules following task breakdown
- ⏳ Write unit tests for each component
- ⏳ Integration testing with voice assistant
- ⏳ End-to-end testing with Bluetooth speaker

---

## Re-evaluated Constitution Check (Post-Design)

*As required by workflow, re-checking constitution compliance after Phase 1:*

- ✅ **Modular Architecture**: Design uses clear layers (drivers/services/lib), interfaces defined in contracts/
- ✅ **Code Elegance**: Each entity has single responsibility, functions will be <30 lines
- ✅ **Reusability**: AudioPlayer and TTSEngine are abstract interfaces, text_preprocessor is standalone
- ✅ **Hardware Abstraction**: Audio hardware isolated in drivers/, mock implementations planned for testing
- ✅ **Observability**: Logging strategy documented in research.md, will use `logging` module
- ✅ **File Organization**: Follows existing src/drivers, src/services, src/lib structure
- ✅ **Performance**: Async patterns documented, targets defined (<3s conversion, <500ms latency)
- ✅ **Type Safety**: Dataclasses used in contracts, type hints required per constitution

**Final Gate Status**: ✅ PASSED - Design maintains all constitutional principles

---

## Next Command

```bash
# Generate task breakdown for implementation
/speckit.tasks
```

This will create `tasks.md` with concrete implementation tasks based on this plan.
