# Research: TTS 语音播放功能

**Feature**: TTS Voice Playback  
**Date**: 2025-11-27  
**Status**: Phase 0 Complete

## Research Overview

本研究解决TTS语音播放功能实现中的关键技术选型和架构决策问题。

## 1. TTS Engine Selection

### Decision: Edge-TTS (Primary) + PiperTTS (Fallback)

**Rationale**:
- **Edge-TTS优势**:
  - 免费使用微软Azure TTS服务,支持多种高质量中文语音(晓晓、云希、云扬等)
  - 无需API密钥,易于集成
  - 语音自然度高,适合对话场景
  - Python库成熟(edge-tts 6.1+),异步支持良好
  
- **PiperTTS作为备选**:
  - 完全离线运行,无需网络连接
  - 隐私保护(不发送数据到云端)
  - 轻量级,适合树莓派等边缘设备
  - 支持ONNX模型,CPU友好

**Alternatives Considered**:
1. **gTTS (Google TTS)**:
   - ❌ 弃用原因: 服务稳定性差,易被限流,语音质量一般
   - 备注: 网络社区报告频繁的HTTP 429错误
   
2. **百度/腾讯云TTS**:
   - ❌ 弃用原因: 需要付费API密钥,增加依赖成本
   - 备注: 适合商业项目,但对个人项目不友好
   
3. **Festival/eSpeak**:
   - ❌ 弃用原因: 中文支持差,语音机械化严重
   - 备注: 适合英文,不适合中文对话场景

### Implementation Notes:
```python
# Edge-TTS: Primary engine for cloud-based TTS
import edge_tts
async def convert_text(text: str, voice: str = "zh-CN-XiaoxiaoNeural"):
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save("/tmp/output.mp3")

# PiperTTS: Fallback for offline scenarios
# piper --model zh_CN-huayan-medium.onnx --output_file output.wav < input.txt
```

---

## 2. Audio Playback Strategy

### Decision: pygame mixer for cross-platform Bluetooth compatibility

**Rationale**:
- **pygame优势**:
  - 跨平台支持(Linux/Windows/macOS)
  - 与PulseAudio/ALSA良好集成,蓝牙音箱兼容性好
  - 支持后台播放、暂停、音量控制
  - 成熟稳定(pygame 2.5+)

**Alternatives Considered**:
1. **pyaudio + wave**:
   - ❌ 弃用原因: 需要手动处理音频流,复杂度高
   - 备注: 适合低级音频操作,但对TTS播放过度设计
   
2. **playsound**:
   - ❌ 弃用原因: 功能简单,不支持中断、暂停等高级操作
   - 备注: 单次播放场景可用,但不适合交互式助手
   
3. **mpg123/ffplay (subprocess调用)**:
   - ❌ 弃用原因: 依赖外部进程,错误处理复杂,不符合Python生态
   - 备注: 性能好但集成度低

### Bluetooth Audio Configuration:
```bash
# Ensure PulseAudio Bluetooth module loaded
pactl load-module module-bluetooth-discover

# Verify Bluetooth sink available
pactl list short sinks | grep bluez
# Output: bluez_output.50_4F_3B_F3_D2_D3.1

# Set default audio output in pygame
export SDL_AUDIODRIVER=pulseaudio
```

---

## 3. Text Preprocessing Requirements

### Decision: Custom TextPreprocessor module for Chinese text normalization

**Rationale**:
- **中文特殊处理需求**:
  - 数字转中文读法: "123" → "一百二十三" 或 "一二三"(根据上下文)
  - 符号处理: "..." → 停顿, "?" → 疑问语气
  - 多音字处理: 依赖TTS引擎内置逻辑(Edge-TTS支持)
  - 长文本分段: 按标点符号分割,避免单次TTS超时

**Key Functions**:
```python
class TextPreprocessor:
    def normalize_numbers(self, text: str) -> str:
        """Convert digits to Chinese pronunciation"""
        # "今天温度25度" → "今天温度二十五度"
        
    def optimize_punctuation(self, text: str) -> str:
        """Optimize punctuation for natural speech"""
        # Remove excessive dots, normalize quotes
        
    def segment_long_text(self, text: str, max_length: int = 200) -> List[str]:
        """Split long text by sentences for streaming TTS"""
        # Split at periods, commas, maintain semantic integrity
```

**Alternatives Considered**:
1. **直接传递原文给TTS**:
   - ❌ 问题: 长文本可能超时,数字读法不自然
   
2. **使用NLP库(如jieba)**:
   - ❌ 过度依赖: 简单场景不需要完整分词,增加依赖复杂度

---

## 4. Performance & Latency Optimization

### Decision: Async TTS conversion + Streaming playback

**Rationale**:
- **异步转换**: 使用asyncio避免阻塞主线程,保持系统响应性
- **流式播放**: Edge-TTS支持流式输出,边转换边播放减少延迟
- **缓存策略**: 常用语句缓存到/tmp/tts_cache/,避免重复转换

**Performance Targets**:
- TTS转换时间: <3秒(100字中文文本)
- 播放启动延迟: <500ms(从转换完成到声音输出)
- 中断响应时间: <200ms(检测到唤醒词时停止播放)

**Implementation Pattern**:
```python
# Streaming TTS example
async def stream_tts(text: str):
    communicate = edge_tts.Communicate(text)
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            yield chunk["data"]  # Stream to audio player

# Cache mechanism
import hashlib
def get_cache_path(text: str, voice: str) -> str:
    hash_key = hashlib.md5(f"{text}:{voice}".encode()).hexdigest()
    return f"/tmp/tts_cache/{hash_key}.mp3"
```

---

## 5. Interruption Handling

### Decision: Event-driven interruption with threading

**Rationale**:
- **Wake Word Detection**: 当检测到唤醒词时,立即停止TTS播放
- **Manual Interrupt**: 支持Ctrl+C中断当前播放
- **Threading**: 播放在独立线程,主线程监听中断事件

**Implementation Pattern**:
```python
import threading

class TTSService:
    def __init__(self):
        self.stop_event = threading.Event()
        
    def play_async(self, audio_file: str):
        """Play audio in background thread"""
        def _play():
            mixer.music.load(audio_file)
            mixer.music.play()
            while mixer.music.get_busy():
                if self.stop_event.is_set():
                    mixer.music.stop()
                    break
                time.sleep(0.1)
        
        thread = threading.Thread(target=_play)
        thread.start()
        
    def interrupt(self):
        """Stop current playback immediately"""
        self.stop_event.set()
```

---

## 6. Configuration Management

### Decision: Extend existing config/.env with TTS parameters

**New Config Parameters**:
```bash
# TTS Engine Selection
TTS_ENGINE=edge-tts          # Options: edge-tts, piper-tts
TTS_VOICE=zh-CN-XiaoxiaoNeural  # Edge-TTS voice name
TTS_FALLBACK_ENGINE=piper-tts   # Fallback when primary fails

# Audio Settings
TTS_SPEED=1.0                # Speech rate (0.5-2.0)
TTS_VOLUME=0.8               # Volume level (0.0-1.0)
TTS_CACHE_ENABLED=true       # Enable audio cache
TTS_CACHE_DIR=/tmp/tts_cache

# Performance Tuning
TTS_MAX_TEXT_LENGTH=500      # Max characters per TTS request
TTS_TIMEOUT=5                # Conversion timeout in seconds
```

**Validation Rules** (in lib/config.py):
- TTS_ENGINE must be in ["edge-tts", "piper-tts"]
- TTS_VOICE must exist in edge-tts voice list
- TTS_SPEED in range [0.5, 2.0]
- TTS_VOLUME in range [0.0, 1.0]

---

## 7. Error Handling & Resilience

### Decision: Graceful degradation with fallback chain

**Error Scenarios**:
1. **Network Failure** (Edge-TTS unavailable):
   - Fallback to PiperTTS (offline)
   - Log warning, user transparent
   
2. **Audio Device Busy**:
   - Wait with timeout (max 2s)
   - Display error message if persistent
   
3. **Invalid Text Input**:
   - Preprocess and sanitize
   - Skip empty/invalid segments

**Implementation**:
```python
class TTSService:
    async def speak(self, text: str) -> bool:
        """Speak with automatic fallback"""
        try:
            # Try primary engine (Edge-TTS)
            await self._edge_tts_speak(text)
            return True
        except NetworkError:
            logger.warning("Edge-TTS unavailable, using Piper fallback")
            return self._piper_tts_speak(text)
        except AudioDeviceError as e:
            logger.error(f"Audio device error: {e}")
            return False
```

---

## Research Summary

| Category | Decision | Key Rationale |
|----------|----------|---------------|
| **TTS Engine** | Edge-TTS + Piper | 云端质量 + 离线备份 |
| **Audio Playback** | pygame mixer | 蓝牙兼容性最佳 |
| **Text Processing** | Custom preprocessor | 中文优化需求 |
| **Async Strategy** | asyncio + threading | 非阻塞高响应 |
| **Interruption** | Event-driven | <200ms响应时间 |
| **Config** | Extend .env | 统一配置管理 |
| **Error Handling** | Fallback chain | 服务高可用性 |

所有技术选型已验证可行性,无NEEDS CLARIFICATION遗留问题。

---

## Next Steps

✅ Phase 0 Complete - Proceed to Phase 1: Design
- Generate data-model.md (TTS entity definitions)
- Create API contracts in /contracts/ (TTSEngine interface)
- Write quickstart.md (developer setup guide)
- Update agent context with new dependencies
