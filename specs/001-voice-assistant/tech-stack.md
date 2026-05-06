# Technology Stack

**Feature**: Voice Assistant (001-voice-assistant)  
**Primary Language**: Python 3.9+  
**Target Platform**: Raspberry Pi 4B / Raspberry Pi OS

## Core Technologies

### 1. Programming Language
- **Python 3.9+**
  - 主要开发语言
  - 丰富的音频处理和AI库生态
  - 适合快速原型开发和迭代

### 2. Speech Recognition
- **whisper.cpp** ✅ 已确定
  - C++实现的Whisper模型，性能优化版本
  - 比Python版本快3-5倍，内存占用更低
  - 本地运行，无需API密钥，保护隐私
  - 支持中文识别
  - 推荐模型：`base` (74MB) - 平衡速度和准确率
  - GitHub: https://github.com/ggerganov/whisper.cpp

### 3. Large Language Model
- **DeepSeek API** ✅ 已确定
  - 兼容OpenAI API格式
  - 端点: https://api.deepseek.com
  - 模型: deepseek-chat
  - Python库: `openai` (配置自定义base_url)

### 4. Wake Word Detection
- **待选择** (推荐以下方案之一)
  - **Porcupine** (推荐) - 轻量级，准确率高
  - **Snowboy** - 开源，但项目已停止维护
  - **Pocketsphinx** - CMU开源，轻量级
  - 可先使用简单的关键词匹配作为原型

### 5. Audio Processing
- **PyAudio** 或 **sounddevice**
  - 麦克风录音
  - 音频流处理
  - 实时监听

- **wave** 或 **soundfile**
  - 音频文件读写
  - WAV格式处理

### 6. Configuration Management
- **python-dotenv**
  - 读取.env配置文件
  - 环境变量管理

- **PyYAML** (可选)
  - 复杂配置结构
  - 配置文件层级管理

### 7. Logging
- **标准库 logging**
  - 结构化日志
  - 日志轮转
  - 多级别日志输出

### 8. HTTP Client
- **requests** 或 **httpx**
  - API调用
  - 重试机制
  - 超时控制

## Python Dependencies (预估)

```txt
# Core
openai>=1.0.0              # DeepSeek API调用
python-dotenv>=1.0.0       # 环境变量管理

# Audio
pyaudio>=0.2.13           # 麦克风录音
sounddevice>=0.4.6        # 备选音频库
wave                       # 标准库，无需安装

# Wake Word Detection (待选择)
# pvporcupine>=2.0.0      # Porcupine
# snowboy>=1.3.0          # Snowboy

# Utilities
requests>=2.31.0          # HTTP客户端
pyyaml>=6.0               # YAML配置

# Development
pytest>=7.4.0             # 单元测试
pytest-asyncio>=0.21.0    # 异步测试
black>=23.0.0             # 代码格式化
pylint>=2.17.0            # 代码检查
mypy>=1.5.0               # 类型检查
```

## System Dependencies

### Raspberry Pi OS 系统依赖
```bash
# 音频相关
sudo apt-get install portaudio19-dev python3-pyaudio alsa-utils

# 编译工具（用于whisper.cpp）
sudo apt-get install build-essential git

# Python开发
sudo apt-get install python3-dev python3-pip
```

### whisper.cpp 安装
```bash
# 克隆仓库
git clone https://github.com/ggerganov/whisper.cpp
cd whisper.cpp

# 编译
make

# 下载模型（base模型，约74MB）
bash ./models/download-ggml-model.sh base

# 测试
./main -m models/ggml-base.bin -f samples/jfk.wav -l zh
```

## Project Structure (预期)

```
assistant/
├── src/
│   ├── drivers/              # 硬件抽象层
│   │   ├── audio_recorder.py   # 麦克风录音
│   │   └── wake_word_detector.py  # 唤醒词检测
│   ├── services/             # 业务逻辑
│   │   ├── speech_recognition.py  # whisper.cpp调用
│   │   ├── llm_client.py         # DeepSeek API客户端
│   │   └── conversation_manager.py  # 对话管理
│   ├── lib/                  # 共享工具
│   │   ├── config.py           # 配置管理
│   │   ├── logger.py           # 日志工具
│   │   └── utils.py            # 通用工具
│   └── main.py               # 入口点
├── tests/
│   ├── unit/
│   └── integration/
├── config/
│   └── .env.example
├── logs/                     # 日志目录
├── models/                   # whisper.cpp模型
├── whisper.cpp/              # whisper.cpp克隆目录
├── requirements.txt
├── pyproject.toml
└── README.md
```

## Performance Considerations

### 树莓派4B性能预估
- **whisper.cpp (base模型)**:
  - 处理时间: ~5-8秒/30秒音频
  - 内存占用: ~200MB
  - CPU占用: ~80-100% (处理时)

- **唤醒词检测**:
  - CPU占用: ~5-10% (待机时)
  - 内存占用: ~50MB

- **DeepSeek API**:
  - 网络延迟: ~1-3秒
  - 不占用本地CPU/内存

- **总体**:
  - 待机内存: ~300MB
  - 处理时内存峰值: ~500MB
  - 待机CPU: ~15%
  - 处理时CPU: ~90%

## Next Steps

1. ✅ 确定技术栈（Python + whisper.cpp + DeepSeek）
2. ⏭️ 运行 `/speckit.plan` 创建详细实现计划
3. ⏭️ 设置开发环境和依赖
4. ⏭️ 按模块实现（Phase 0 → Phase 1 → Phase 2）
