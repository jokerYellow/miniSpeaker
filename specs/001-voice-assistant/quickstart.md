# 快速开始指南

## 目标

在树莓派上快速部署和运行语音助手，完成从环境搭建到第一次对话的全流程。

---

## 前置条件

### 硬件要求
- **树莓派**: Raspberry Pi 4B (推荐4GB+内存)
- **操作系统**: Raspberry Pi OS (Bookworm或更新版本)
- **麦克风**: USB音频设备（已验证：USB Audio Device card 2）
- **存储空间**: ≥2GB可用空间（用于模型和依赖）

### 软件要求
- Python 3.9+
- Git
- 网络连接（用于下载模型和依赖）

---

## 第一步：克隆项目

```bash
cd ~/Documents
git clone <仓库地址> assistant
cd assistant
git checkout 001-voice-assistant
```

---

## 第二步：编译 whisper.cpp

### 1. 安装依赖
```bash
sudo apt update
sudo apt install -y build-essential cmake git
```

### 2. 克隆并编译
```bash
cd ~/
git clone https://github.com/ggerganov/whisper.cpp.git
cd whisper.cpp
make
```

### 3. 下载模型（推荐base模型）
```bash
# 下载base模型（74MB，适合树莓派）
bash ./models/download-ggml-model.sh base

# 可选：下载tiny模型（更快但准确度低）
# bash ./models/download-ggml-model.sh tiny
```

### 4. 测试模型
```bash
# 录制测试音频（5秒）
arecord -D hw:2,0 -f S16_LE -r 16000 -c 1 -d 5 /tmp/test.wav

# 转录测试
./main -m models/ggml-base.bin -f /tmp/test.wav -l zh
```

**预期输出**: 识别出的中文文本（5-8秒处理时间）

---

## 第三步：安装 Python 依赖

### 1. 安装 uv（快速依赖管理）
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.bashrc
```

### 2. 创建虚拟环境并安装依赖
```bash
cd ~/Documents/assistant
uv venv
source .venv/bin/activate

# 安装依赖
uv pip install \
    sounddevice \
    numpy \
    pvporcupine \
    openai \
    python-dotenv \
    pytest \
    pytest-asyncio
```

---

## 第四步：配置唤醒词（Porcupine）

### 1. 注册 Porcupine 账号
访问 [Picovoice Console](https://console.picovoice.ai/)，注册免费账号。

### 2. 训练自定义唤醒词
1. 登录控制台
2. 进入 **Porcupine** → **Custom Wake Words**
3. 创建新唤醒词：`豆包`（拼音：`dou bao`）
4. 下载生成的 `.ppn` 文件（如 `doubao_raspberry-pi.ppn`）

### 3. 放置模型文件
```bash
mkdir -p ~/Documents/assistant/models
cp ~/Downloads/doubao_raspberry-pi.ppn ~/Documents/assistant/models/
```

### 4. 获取 Access Key
- 在 Picovoice Console 的 **Settings** → **Access Keys** 中复制你的密钥

---

## 第五步：配置环境变量

### 1. 创建 .env 文件
```bash
cd ~/Documents/assistant
cp specs/001-voice-assistant/.env.example .env
```

### 2. 编辑配置
```bash
nano .env
```

填入以下内容：

```env
# DeepSeek API配置
DEEPSEEK_API_KEY=sk-your-api-key-here
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_MODEL=deepseek-chat

# Whisper.cpp配置
WHISPER_CPP_PATH=/home/yaqinghuang/whisper.cpp/main
WHISPER_MODEL_PATH=/home/yaqinghuang/whisper.cpp/models/ggml-base.bin
WHISPER_LANGUAGE=zh

# Porcupine配置
PORCUPINE_ACCESS_KEY=<你的Porcupine Access Key>
PORCUPINE_MODEL_PATH=/home/yaqinghuang/Documents/assistant/models/doubao_raspberry-pi.ppn
PORCUPINE_SENSITIVITY=0.7

# 音频设备配置
AUDIO_DEVICE_INDEX=2  # 使用 arecord -l 查看你的设备编号
AUDIO_SAMPLE_RATE=16000
AUDIO_CHANNELS=1

# 日志配置
LOG_LEVEL=INFO
LOG_FILE=/home/yaqinghuang/Documents/assistant/logs/assistant.log
```

**保存**: `Ctrl+O` → `Enter` → `Ctrl+X`

---

## 第六步：首次运行

### 1. 启动助手
```bash
cd ~/Documents/assistant
source .venv/bin/activate
python src/main.py
```

### 2. 预期输出
```
[INFO] 正在初始化语音助手...
[INFO] 加载Porcupine唤醒词检测器: 豆包
[INFO] 加载Whisper语音识别模型: ggml-base.bin
[INFO] 连接DeepSeek API...
[INFO] 助手已就绪，等待唤醒词...
```

### 3. 测试对话
1. **说出唤醒词**: "豆包"
2. **等待提示音**: 听到"叮"声后开始说话
3. **说出问题**: 如"今天天气怎么样？"
4. **查看响应**: 终端显示识别文本和LLM回复

---

## 第七步：查看日志

### 实时查看日志
```bash
tail -f ~/Documents/assistant/logs/assistant.log
```

### 日志格式示例
```json
{
  "timestamp": "2024-01-15T10:30:45.123Z",
  "event": "wake_word_detected",
  "keyword": "豆包",
  "confidence": 0.92
}
{
  "timestamp": "2024-01-15T10:30:52.456Z",
  "event": "transcription_completed",
  "text": "今天天气怎么样？",
  "duration_ms": 6200
}
{
  "timestamp": "2024-01-15T10:30:55.789Z",
  "event": "llm_response_received",
  "response": "抱歉，我无法获取实时天气信息...",
  "latency_ms": 3200
}
```

---

## 故障排除

### 问题1: 麦克风无法识别
```bash
# 检查音频设备
arecord -l

# 测试录音
arecord -D hw:X,0 -f S16_LE -r 16000 -c 1 -d 3 /tmp/test.wav
aplay /tmp/test.wav
```

### 问题2: Whisper识别超时
- **原因**: 树莓派性能不足
- **解决**:
  ```bash
  # 使用更小的模型
  bash ~/whisper.cpp/models/download-ggml-model.sh tiny
  # 修改 .env 中的 WHISPER_MODEL_PATH
  ```

### 问题3: DeepSeek API连接失败
```bash
# 测试API连接
curl -X POST https://api.deepseek.com/v1/chat/completions \
  -H "Authorization: Bearer sk-your-api-key-here" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "deepseek-chat",
    "messages": [{"role": "user", "content": "你好"}]
  }'
```

### 问题4: Porcupine唤醒词不响应
- **检查灵敏度**: 尝试提高 `PORCUPINE_SENSITIVITY` 到 `0.9`
- **检查模型路径**: 确认 `.ppn` 文件存在
- **测试Access Key**: 确保密钥有效且未过期

---

## 下一步

- **查看完整文档**: `docs/architecture.md`
- **运行测试**: `pytest tests/`
- **开始开发**: 阅读 `specs/001-voice-assistant/plan.md`

---

## 快速命令参考

```bash
# 启动助手
cd ~/Documents/assistant && source .venv/bin/activate && python src/main.py

# 查看日志
tail -f logs/assistant.log

# 运行测试
pytest tests/ -v

# 更新依赖
uv pip sync requirements.txt

# 停止助手
Ctrl+C
```

---

## 资源链接

- [Whisper.cpp GitHub](https://github.com/ggerganov/whisper.cpp)
- [Picovoice Console](https://console.picovoice.ai/)
- [DeepSeek API文档](https://platform.deepseek.com/docs)
- [项目Constitution](../../.specify/memory/constitution.md)

---

**完成！** 现在你可以开始与助手对话了。如有问题，请查看日志或提交Issue。
