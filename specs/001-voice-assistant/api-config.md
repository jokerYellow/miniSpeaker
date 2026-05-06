# API Configuration Reference

**Feature**: Voice Assistant (001-voice-assistant)  
**Created**: 2025-11-26  
**Purpose**: 记录API密钥和服务配置信息  
**Language**: Python 3.9+  
**Speech Recognition**: whisper.cpp (本地运行)

## DeepSeek API 配置

已确认的配置信息：

```env
OPENAI_API_KEY="sk-your-api-key-here"
OPENAI_API_BASE="https://api.deepseek.com"
OPENAI_MODEL="deepseek-chat"
```

### 使用说明

1. **API兼容性**: DeepSeek API 兼容 OpenAI API 格式，可以使用 `openai` Python 库
2. **端点**: 使用自定义的 `api.deepseek.com` 而不是 OpenAI 默认端点
3. **模型**: 使用 `deepseek-chat` 模型进行对话

### 安全注意事项

⚠️ **重要**: 
- 此配置文件包含敏感API密钥，仅用于开发规划参考
- 实际实现时，密钥应保存在 `.env` 文件中（已添加到 `.gitignore`）
- 不要将包含真实密钥的文件提交到版本控制系统
- 生产环境应使用环境变量或密钥管理服务

## 待配置的服务

### 语音识别服务 ✅ 已确定

**选定方案**: **whisper.cpp** (本地运行)

**选择理由**:
- ✅ C++实现，性能优于Python版Whisper（快3-5倍）
- ✅ 内存占用更低，适合树莓派4B
- ✅ 无需API密钥，完全本地运行，无隐私顾虑
- ✅ 支持多种模型大小（tiny/base/small/medium/large）
- ✅ 支持中文识别
- ✅ 可通过Python子进程或绑定调用

**推荐模型大小**（树莓派4B）:
- `tiny` (39M) - 最快，准确率约80%，推荐用于原型开发
- `base` (74M) - 平衡，准确率约85%，推荐用于生产环境
- `small` (244M) - 较慢，准确率约90%，如果性能可接受可使用

**安装和配置**:
```bash
# 编译whisper.cpp
git clone https://github.com/ggerganov/whisper.cpp
cd whisper.cpp
make

# 下载模型（选择base模型）
bash ./models/download-ggml-model.sh base

# 测试
./main -m models/ggml-base.bin -f samples/jfk.wav
```

**Python调用方式**:
```python
import subprocess

def transcribe_audio(audio_file):
    result = subprocess.run(
        ['./whisper.cpp/main', '-m', 'models/ggml-base.bin', 
         '-f', audio_file, '-l', 'zh'],
        capture_output=True, text=True
    )
    return result.stdout
```

### 唤醒词检测服务
需要选择以下方案之一：
- **Porcupine** (Picovoice提供，有免费层级)
- **Snowboy** (开源，但项目已停止维护)
- **Pocketsphinx** (CMU开源，轻量级)
- **自训练模型** (使用 `tensorflow-lite` 或 `pytorch-mobile`)

推荐：**Porcupine** (准确度高，资源占用低，适合树莓派)

## 配置文件位置

实现时建议的配置文件结构：
```
project-root/
├── .env                    # 实际配置（不提交到Git）
├── .env.example            # 配置模板（提交到Git）
├── config/
│   ├── default.yaml        # 默认配置
│   └── production.yaml     # 生产环境配置
└── .gitignore              # 忽略 .env 和密钥文件
```

## 下一步

在进入 `/speckit.plan` 阶段后，将根据此配置信息：
1. 确定具体的技术栈选择
2. 设计配置管理模块
3. 实现密钥加密和安全存储机制
