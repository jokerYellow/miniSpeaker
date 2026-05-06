# Implementation Plan: Voice Assistant

**Branch**: `001-voice-assistant` | **Date**: 2025-11-26 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-voice-assistant/spec.md`

## Summary

实现一个基于Python的语音助手，支持通过唤醒词"豆包"触发录音，使用whisper.cpp进行本地语音识别，调用DeepSeek API获取大模型回答，并在终端显示结果同时记录到日志。核心功能包括：唤醒词检测、音频录制、语音识别、大模型对话、多轮对话管理、完整的日志记录和错误处理。

**技术方案**：Python 3.9+ + whisper.cpp（本地语音识别）+ DeepSeek API（大模型）+ 唤醒词检测库（Porcupine/Pocketsphinx）+ PyAudio/sounddevice（音频处理）。采用模块化架构，将硬件抽象（drivers/）、业务逻辑（services/）和工具库（lib/）清晰分离。

## Technical Context

**Language/Version**: Python 3.9+  
**Primary Dependencies**: 
- `openai>=1.0.0` (DeepSeek API兼容客户端)
- `pyaudio>=0.2.13` 或 `sounddevice>=0.4.6` (音频录制)
- `python-dotenv>=1.0.0` (配置管理)
- `requests>=2.31.0` (HTTP客户端)
- whisper.cpp (C++编译，通过子进程调用)
- 唤醒词检测库：Porcupine (推荐) 或 Pocketsphinx

**Storage**: 
- 文件系统存储：音频文件（WAV格式）、日志文件（JSON + 文本）
- 无需数据库，使用JSON文件保存对话历史和配置

**Testing**: pytest + pytest-asyncio (单元测试、集成测试)

**Target Platform**: Raspberry Pi 4B / Raspberry Pi OS (Debian-based Linux)

**Project Type**: 单项目结构（single project）

**Performance Goals**: 
- 唤醒词检测延迟 < 500ms
- 语音识别处理时间 < 8秒/30秒音频
- 端到端响应时间 < 20秒
- 待机CPU占用 < 15%
- 处理时CPU占用可达90%（可接受）

**Constraints**: 
- 内存限制：待机 < 300MB，峰值 < 500MB
- 存储空间：至少2GB可用（模型、音频、日志）
- 网络依赖：DeepSeek API需要网络连接
- 硬件依赖：USB麦克风必须可用
- 实时性要求：唤醒词检测需低延迟

**Scale/Scope**: 
- 单用户使用
- 支持24小时连续运行
- 日处理对话量：约100次
- 日志保留：按10MB轮转，保留最近10个文件

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### I. Modular Architecture ✅ PASS
- **检查项**: 每个功能实现为独立、自包含模块，单一职责，接口清晰，无循环依赖
- **评估**: 
  - ✅ 硬件抽象层（drivers/）：audio_recorder.py, wake_word_detector.py 独立模块
  - ✅ 业务逻辑层（services/）：speech_recognition.py, llm_client.py, conversation_manager.py 职责分离
  - ✅ 工具库（lib/）：config.py, logger.py 可复用组件
  - ✅ 每个模块通过抽象基类定义接口（ABC），支持依赖注入和Mock测试
- **结论**: 设计符合模块化原则，通过

### II. Code Elegance & Simplicity ✅ PASS
- **检查项**: 函数≤30行，文件≤300行，显式优于隐式，命名清晰，无魔法数字
- **评估**:
  - ✅ 配置使用.env外部化，所有阈值参数命名常量
  - ✅ 模块设计简单直接：一个模块一个职责
  - ✅ 函数命名遵循动词+名词模式（record_audio, detect_wake_word, transcribe_audio）
  - ✅ 代码质量门禁：pylint≥8.0, black格式化, mypy类型检查
- **结论**: 设计遵循简洁原则，通过

### III. Reusability First ✅ PASS
- **检查项**: 硬件交互抽象化，业务逻辑与硬件分离，配置外部化
- **评估**:
  - ✅ AudioRecorder抽象接口，支持PyAudio/sounddevice多种实现
  - ✅ WakeWordDetector抽象接口，支持Porcupine/Pocketsphinx/自定义实现
  - ✅ SpeechRecognizer抽象接口，支持whisper.cpp/Whisper API多种后端
  - ✅ 所有配置通过.env和config.py管理，无硬编码
  - ✅ lib/工具模块（logger, config, utils）可直接复用到其他树莓派项目
- **结论**: 设计充分考虑复用性，通过

### IV. Hardware Abstraction ✅ PASS
- **检查项**: GPIO/I2C/SPI/音频设备通过抽象接口访问，Mock实现支持无硬件测试
- **评估**:
  - ✅ drivers/audio_recorder.py提供抽象基类AudioRecorderInterface
  - ✅ MockAudioRecorder实现用于单元测试（无需真实麦克风）
  - ✅ 设备配置从.env读取，支持不同硬件切换
  - ✅ 错误处理：设备不可用时优雅失败，清晰错误提示
  - ✅ 资源管理：使用context manager确保设备关闭
- **结论**: 硬件抽象设计完善，通过

### V. Observability & Debugging ✅ PASS
- **检查项**: 结构化日志，分级记录（DEBUG/INFO/WARNING/ERROR），模块独立logger
- **评估**:
  - ✅ 使用Python标准logging模块，每个模块独立logger
  - ✅ 多级别日志：DEBUG（详细trace）, INFO（关键事件）, WARNING（异常）, ERROR（失败）
  - ✅ 日志包含上下文：时间戳、模块名、操作参数、设备ID
  - ✅ 结构化对话日志：JSON格式保存用户输入、助手回答、音频路径
  - ✅ 日志轮转：10MB自动创建新文件
- **结论**: 可观测性设计完善，通过

### Hardware-Specific Standards ✅ PASS
- **设备管理**:
  - ✅ 麦克风访问失败时优雅降级，终端显示错误提示
  - ✅ 初始化时验证设备可用性（arecord -l检查）
  - ✅ 长时间运行的监听操作支持中断（SIGINT/SIGTERM处理）
  - ✅ 资源清理：finally块或__exit__确保设备关闭
  
- **性能考量**:
  - ✅ 目标适配树莓派4B：待机CPU<15%, 内存<300MB
  - ✅ 音频处理：使用whisper.cpp优化性能（比Python版快3-5倍）
  - ✅ 内存管理：避免大文件完全加载，流式处理音频
  - ✅ CPU管理：唤醒词检测使用轻量级模型，检查可用核心数

### Code Quality Gates ✅ PASS
- ✅ pylint评分≥8.0/10
- ✅ black代码格式化（PEP 8）
- ✅ mypy类型提示检查
- ✅ 所有public函数/类包含docstring（Google风格）

**总结**: 所有宪章检查项通过 ✅  
**违规项**: 无  
**复杂度追踪**: 不需要（无违规需要论证）

## Project Structure

### Documentation (this feature)

```text
specs/001-voice-assistant/
├── spec.md                 # 功能规范（已完成）
├── plan.md                 # 本文件 - 实现计划
├── research.md             # Phase 0 输出 - 技术研究
├── data-model.md           # Phase 1 输出 - 数据模型
├── quickstart.md           # Phase 1 输出 - 快速开始
├── contracts/              # Phase 1 输出 - 模块接口定义
│   ├── audio_recorder.py      # AudioRecorder接口
│   ├── wake_word_detector.py  # WakeWordDetector接口
│   ├── speech_recognizer.py   # SpeechRecognizer接口
│   ├── llm_client.py          # LLMClient接口
│   └── conversation_manager.py # ConversationManager接口
├── api-config.md           # API配置文档（已完成）
├── tech-stack.md           # 技术栈说明（已完成）
├── .env.example            # 配置模板（已完成）
└── checklists/
    └── requirements.md     # 需求检查清单（已完成）
```

### Source Code (repository root)

采用**单项目结构**（符合宪章和技术上下文）：

```text
assistant/                     # 项目根目录
├── src/
│   ├── drivers/              # 硬件抽象层
│   │   ├── __init__.py
│   │   ├── audio_recorder.py          # 麦克风录音（PyAudio/sounddevice）
│   │   ├── mock_audio_recorder.py     # Mock实现（测试用）
│   │   ├── wake_word_detector.py      # 唤醒词检测（Porcupine/Pocketsphinx）
│   │   └── mock_wake_word_detector.py # Mock实现（测试用）
│   │
│   ├── services/             # 业务逻辑层
│   │   ├── __init__.py
│   │   ├── speech_recognition.py      # whisper.cpp调用封装
│   │   ├── llm_client.py              # DeepSeek API客户端
│   │   ├── conversation_manager.py    # 多轮对话管理
│   │   └── voice_assistant.py         # 核心协调器（组合所有服务）
│   │
│   ├── lib/                  # 共享工具库
│   │   ├── __init__.py
│   │   ├── config.py          # 配置管理（读取.env）
│   │   ├── logger.py          # 日志工具（结构化日志）
│   │   ├── audio_utils.py     # 音频工具（VAD、格式转换）
│   │   └── exceptions.py      # 自定义异常
│   │
│   └── main.py               # 程序入口点
│
├── tests/                    # 测试目录
│   ├── unit/                 # 单元测试
│   │   ├── test_audio_recorder.py
│   │   ├── test_wake_word_detector.py
│   │   ├── test_speech_recognition.py
│   │   ├── test_llm_client.py
│   │   ├── test_conversation_manager.py
│   │   └── test_config.py
│   │
│   └── integration/          # 集成测试
│       ├── test_voice_interaction.py   # 完整交互流程
│       └── test_hardware.py            # 硬件集成（需真实设备）
│
├── config/                   # 配置文件
│   ├── .env                  # 实际配置（不提交Git）
│   └── .env.example          # 配置模板（从specs/复制）
│
├── logs/                     # 日志目录（运行时创建）
│   ├── audio/                # 录音文件保存
│   ├── assistant.log         # 调试日志
│   └── conversations.json    # 对话记录日志
│
├── models/                   # whisper.cpp模型文件
│   └── ggml-base.bin         # Whisper base模型（下载）
│
├── whisper.cpp/              # whisper.cpp克隆目录
│   ├── main                  # 编译后的可执行文件
│   └── models/               # 模型下载脚本
│
├── requirements.txt          # Python依赖
├── requirements-dev.txt      # 开发依赖
├── pyproject.toml            # 项目配置（black, pylint, mypy）
├── .gitignore                # Git忽略文件
├── README.md                 # 项目说明
└── setup.py                  # 可选：打包配置
```

**Structure Decision**: 

选择**单项目结构**（Option 1）的原因：

1. **项目规模**: 单个应用，无前后端分离，无多平台需求
2. **部署方式**: 树莓派本地运行，无分布式架构
3. **宪章符合性**: 模块化架构通过分层目录实现（drivers/services/lib），满足SRP原则
4. **复用性**: lib/目录下的工具可轻松提取到其他树莓派项目
5. **简洁性**: 避免不必要的复杂性，符合宪章"Code Elegance & Simplicity"原则

关键目录作用：
- `src/drivers/`: 硬件抽象，隔离音频设备依赖
- `src/services/`: 业务逻辑，可独立测试和复用
- `src/lib/`: 通用工具，完全独立，可提取为单独包
- `tests/`: 单元测试和集成测试分离
- `models/`, `whisper.cpp/`: 外部依赖，与源码分离
- `logs/`: 运行时数据，不纳入版本控制
