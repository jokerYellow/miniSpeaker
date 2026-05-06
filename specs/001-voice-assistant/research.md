# Research: Voice Assistant

**Feature**: 001-voice-assistant  
**Phase**: 0 - Outline & Research  
**Purpose**: 技术选型研究、最佳实践和关键决策

## Research Tasks

基于Technical Context中的NEEDS CLARIFICATION项和技术选型，本阶段研究以下主题：

1. 唤醒词检测技术选型
2. whisper.cpp在树莓派上的性能优化
3. Python音频处理最佳实践
4. DeepSeek API使用模式和限流处理
5. 多轮对话上下文管理策略

---

## 1. 唤醒词检测技术选型

### 决策：选择Porcupine

**备选方案**:
- ✅ **Porcupine (Picovoice)** - 推荐
- ❌ Snowboy - 项目已停止维护（2020年归档）
- ❌ Pocketsphinx - 准确率较低，误唤醒率高
- ❌ 自训练模型 - 开发成本高，时间不足

**选择Porcupine的理由**:
1. **性能优异**: CPU占用<5%, 内存<50MB, 延迟<500ms
2. **准确率高**: 唤醒词识别率>95%, 误唤醒率<1次/小时
3. **树莓派友好**: 官方支持ARM架构，有专门优化
4. **免费层级**: 提供免费访问密钥（每月有请求限制）
5. **Python库**: 官方`pvporcupine` Python包，易于集成
6. **自定义唤醒词**: 支持在线训练自定义唤醒词（"豆包"）

**集成方案**:
```python
import pvporcupine

# 初始化（需要access_key和自定义唤醒词文件）
porcupine = pvporcupine.create(
    access_key='YOUR_ACCESS_KEY',
    keyword_paths=['path/to/douBao_raspberry-pi.ppn']
)

# 实时检测
audio_frame = get_audio_frame()  # 512 samples, 16kHz
keyword_index = porcupine.process(audio_frame)
if keyword_index >= 0:
    print("唤醒词检测到！")
```

**备选方案（如果Porcupine不可用）**:
使用**Pocketsphinx**作为降级方案，虽然准确率较低但完全开源免费。

---

## 2. whisper.cpp性能优化

### 决策：使用base模型 + 4线程

**模型大小比较**:
| 模型 | 大小 | 速度(30s音频) | 准确率 | 推荐场景 |
|------|------|--------------|--------|---------|
| tiny | 39MB | 2-3秒 | ~80% | 原型开发 |
| **base** | **74MB** | **5-8秒** | **~85-90%** | **生产推荐** ✅ |
| small | 244MB | 15-20秒 | ~90-93% | 高准确率需求 |
| medium | 769MB | 40-60秒 | ~95% | 不适合树莓派 |

**选择base模型的理由**:
1. 平衡性能和准确率：5-8秒处理时间可接受
2. 内存占用合理：约200MB，符合500MB限制
3. 中文识别效果好：base模型对中文支持充分
4. 模型文件适中：74MB, 下载和存储成本低

**性能优化配置**:
```bash
# 编译时启用ARM NEON优化
make UNAME_M=aarch64

# 运行时配置
./main \
  -m models/ggml-base.bin \
  -f audio.wav \
  -l zh \
  -t 4 \              # 使用4线程（树莓派4B有4核）
  --no-timestamps \   # 禁用时间戳加速
  -nt                 # no-translate模式
```

**Python调用最佳实践**:
```python
import subprocess
import os

def transcribe_audio(audio_path: str, threads: int = 4) -> str:
    """使用whisper.cpp转录音频"""
    result = subprocess.run(
        [
            './whisper.cpp/main',
            '-m', 'models/ggml-base.bin',
            '-f', audio_path,
            '-l', 'zh',
            '-t', str(threads),
            '--no-timestamps',
            '-nt'
        ],
        capture_output=True,
        text=True,
        timeout=30  # 防止卡死
    )
    
    if result.returncode != 0:
        raise RuntimeError(f"Whisper failed: {result.stderr}")
    
    # 解析输出，提取转录文本
    return parse_whisper_output(result.stdout)
```

**替代方案**:
如果性能不足，考虑：
1. 降级到tiny模型（牺牲准确率换速度）
2. 使用Whisper API（需要网络，增加延迟）

---

## 3. Python音频处理最佳实践

### 决策：使用sounddevice + scipy

**备选方案对比**:
| 库 | 优势 | 劣势 | 推荐度 |
|---|------|------|--------|
| **sounddevice** | NumPy友好, 跨平台, 简单API | 需要PortAudio | ✅ 推荐 |
| PyAudio | 成熟稳定 | API复杂, NumPy集成差 | ⭕ 备选 |
| pyalsaaudio | 直接ALSA访问 | Linux only, 底层API | ❌ 不推荐 |

**选择sounddevice的理由**:
1. API简洁，易于使用
2. 与NumPy无缝集成（whisper需要NumPy数组）
3. 支持回调模式（实时流处理）
4. 跨平台兼容性好

**录音实现示例**:
```python
import sounddevice as sd
import numpy as np
import wave

def record_audio(duration: float, sample_rate: int = 16000) -> np.ndarray:
    """录制音频"""
    print("🎤 正在监听...")
    audio = sd.rec(
        int(duration * sample_rate),
        samplerate=sample_rate,
        channels=1,
        dtype='int16'
    )
    sd.wait()  # 等待录音完成
    return audio

def save_wav(audio: np.ndarray, filepath: str, sample_rate: int = 16000):
    """保存为WAV文件"""
    with wave.open(filepath, 'w') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        wf.writeframes(audio.tobytes())
```

**静音检测（VAD - Voice Activity Detection）**:
```python
def detect_silence(audio: np.ndarray, threshold: float = 0.01) -> bool:
    """检测是否静音"""
    rms = np.sqrt(np.mean(audio**2))
    return rms < threshold
```

---

## 4. DeepSeek API使用模式

### 决策：使用openai库 + 重试机制

**API兼容性**:
DeepSeek完全兼容OpenAI API格式，可直接使用`openai` Python库：

```python
from openai import OpenAI

client = OpenAI(
    api_key="sk-your-api-key-here",
    base_url="https://api.deepseek.com"
)

response = client.chat.completions.create(
    model="deepseek-chat",
    messages=[
        {"role": "system", "content": "你是一个有用的助手"},
        {"role": "user", "content": "今天天气怎么样？"}
    ],
    temperature=0.7,
    max_tokens=500
)

answer = response.choices[0].message.content
```

**错误处理和重试**:
```python
import time
from openai import OpenAI, OpenAIError

def call_llm_with_retry(messages: list, max_retries: int = 3) -> str:
    """带重试的LLM调用"""
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=messages,
                timeout=10  # 10秒超时
            )
            return response.choices[0].message.content
        
        except OpenAIError as e:
            if attempt == max_retries - 1:
                raise
            
            # 指数退避
            wait_time = 2 ** attempt
            print(f"⚠️ API调用失败，{wait_time}秒后重试...")
            time.sleep(wait_time)
```

**Rate Limiting处理**:
- DeepSeek API有速率限制（具体限制查看文档）
- 使用exponential backoff处理429错误
- 记录API调用日志，监控配额使用

---

## 5. 多轮对话上下文管理

### 决策：滑动窗口 + Token计数

**策略**:
保留最近N轮对话，超过限制时丢弃最旧的对话。

```python
class ConversationManager:
    def __init__(self, max_history: int = 10, max_tokens: int = 4000):
        self.messages = [
            {"role": "system", "content": "你是一个有用的语音助手"}
        ]
        self.max_history = max_history
        self.max_tokens = max_tokens
    
    def add_user_message(self, text: str):
        """添加用户消息"""
        self.messages.append({"role": "user", "content": text})
        self._trim_history()
    
    def add_assistant_message(self, text: str):
        """添加助手回复"""
        self.messages.append({"role": "assistant", "content": text})
        self._trim_history()
    
    def _trim_history(self):
        """修剪历史记录"""
        # 保持system消息 + 最近N轮对话
        if len(self.messages) > self.max_history * 2 + 1:
            # 保留system + 最近max_history轮
            self.messages = [self.messages[0]] + self.messages[-(self.max_history * 2):]
    
    def get_messages(self) -> list:
        """获取消息列表用于API调用"""
        return self.messages.copy()
    
    def clear(self):
        """清空对话历史"""
        self.messages = [self.messages[0]]  # 保留system消息
```

**Token计数（可选增强）**:
```python
def estimate_tokens(text: str) -> int:
    """估算文本token数（简单估算：中文约0.5字/token）"""
    return int(len(text) * 0.5)
```

**清空历史触发**:
用户可通过语音指令触发：
- "豆包，清空历史"
- "豆包，新对话"
- "豆包，重新开始"

使用简单关键词匹配识别清空意图。

---

## 关键决策总结

| 技术选型 | 决策 | 理由 |
|---------|------|------|
| 唤醒词检测 | Porcupine | 准确率高、树莓派优化、Python集成简单 |
| 语音识别 | whisper.cpp base模型 | 性能与准确率平衡，5-8秒处理时间可接受 |
| 音频处理 | sounddevice | API简洁、NumPy友好、跨平台 |
| LLM API | DeepSeek (OpenAI兼容) | 已提供密钥，API成熟易用 |
| 对话管理 | 滑动窗口（10轮） | 简单有效，防止token超限 |
| 日志格式 | JSON (对话) + 文本 (调试) | 结构化易分析，调试日志可读 |

## 待办事项

- [ ] 注册Porcupine账号获取access_key
- [ ] 在Porcupine Console训练"豆包"自定义唤醒词
- [ ] 下载whisper.cpp base模型（bash ./models/download-ggml-model.sh base）
- [ ] 测试sounddevice在树莓派上的音频录制
- [ ] 验证DeepSeek API密钥有效性
- [ ] 确定最终日志格式和轮转策略
