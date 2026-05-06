# Data Model: TTS 语音播放功能

**Feature**: TTS Voice Playback  
**Date**: 2025-11-27  
**Version**: 1.0

## Entity Overview

TTS功能涉及的核心实体及其关系:

```
TTSRequest → TTSEngine → AudioData → AudioPlayer → PlaybackState
     ↓           ↓
TextPreprocessor  TTSCache
```

---

## 1. TTSRequest (TTS请求)

**Purpose**: 表示单次TTS转换请求

**Attributes**:
| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| text | str | ✅ | - | 待转换文本 |
| voice | str | ❌ | "zh-CN-XiaoxiaoNeural" | 语音名称 |
| speed | float | ❌ | 1.0 | 语速(0.5-2.0) |
| volume | float | ❌ | 0.8 | 音量(0.0-1.0) |
| format | str | ❌ | "mp3" | 音频格式 |
| priority | int | ❌ | 0 | 优先级(越大越高) |

**Validation Rules**:
- `text` 不能为空或纯空白字符
- `speed` 必须在 [0.5, 2.0] 范围内
- `volume` 必须在 [0.0, 1.0] 范围内
- `format` 必须为 "mp3", "wav", "ogg" 之一

**Example**:
```python
request = TTSRequest(
    text="你好,我是语音助手",
    voice="zh-CN-XiaoxiaoNeural",
    speed=1.2,
    volume=0.9
)
```

---

## 2. AudioData (音频数据)

**Purpose**: 表示TTS转换生成的音频数据

**Attributes**:
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| file_path | Path | ✅ | 音频文件路径 |
| duration | float | ✅ | 音频时长(秒) |
| format | str | ✅ | 音频格式(mp3/wav) |
| sample_rate | int | ✅ | 采样率(Hz) |
| channels | int | ✅ | 声道数(1=单声道,2=立体声) |
| bitrate | int | ❌ | 比特率(kbps) |
| source_text | str | ✅ | 原始文本(用于缓存) |
| created_at | datetime | ✅ | 创建时间 |

**Relationships**:
- Created by: `TTSEngine`
- Consumed by: `AudioPlayer`
- May be cached in: `TTSCache`

**Example**:
```python
audio = AudioData(
    file_path=Path("/tmp/tts_cache/abc123.mp3"),
    duration=3.5,
    format="mp3",
    sample_rate=24000,
    channels=1,
    source_text="你好,我是语音助手"
)
```

---

## 3. PlaybackState (播放状态)

**Purpose**: 跟踪当前音频播放状态

**States** (Enum):
```python
class PlaybackState(Enum):
    IDLE = "idle"              # 空闲,无播放任务
    CONVERTING = "converting"  # TTS转换中
    PLAYING = "playing"        # 正在播放
    PAUSED = "paused"          # 暂停
    INTERRUPTED = "interrupted" # 被中断
    ERROR = "error"            # 错误状态
```

**State Transitions**:
```
IDLE → CONVERTING → PLAYING → IDLE
                 ↓      ↓
              ERROR  INTERRUPTED
                 ↓      ↓
               IDLE ← IDLE
```

**Attributes**:
| Field | Type | Description |
|-------|------|-------------|
| state | PlaybackState | 当前状态 |
| current_audio | AudioData | 当前播放音频(可选) |
| position | float | 播放位置(秒) |
| error_message | str | 错误信息(仅ERROR状态) |

**Example**:
```python
state = PlaybackState(
    state=PlaybackState.PLAYING,
    current_audio=audio_data,
    position=1.5
)
```

---

## 4. TTSCache (TTS缓存)

**Purpose**: 缓存常用语句的音频文件,减少重复转换

**Attributes**:
| Field | Type | Description |
|-------|------|-------------|
| cache_key | str | 缓存键(text+voice的hash) |
| file_path | Path | 缓存文件路径 |
| text | str | 原始文本 |
| voice | str | 语音名称 |
| created_at | datetime | 创建时间 |
| last_accessed | datetime | 最后访问时间 |
| access_count | int | 访问次数 |

**Cache Strategy**:
- **Key Generation**: `MD5(text + voice + speed)`
- **Storage**: `/tmp/tts_cache/` (临时目录)
- **Expiration**: 7天未访问自动清理
- **Max Size**: 50MB (LRU淘汰策略)

**Example**:
```python
cache_entry = TTSCache(
    cache_key="a3d5e9f7...",
    file_path=Path("/tmp/tts_cache/a3d5e9f7.mp3"),
    text="你好",
    voice="zh-CN-XiaoxiaoNeural",
    created_at=datetime.now(),
    access_count=5
)
```

---

## 5. TTSConfig (TTS配置)

**Purpose**: 系统级TTS配置参数

**Attributes**:
| Field | Type | Default | Description |
|-------|------|---------|-------------|
| engine | str | "edge-tts" | 主TTS引擎 |
| fallback_engine | str | "piper-tts" | 备用引擎 |
| default_voice | str | "zh-CN-XiaoxiaoNeural" | 默认语音 |
| default_speed | float | 1.0 | 默认语速 |
| default_volume | float | 0.8 | 默认音量 |
| cache_enabled | bool | True | 启用缓存 |
| cache_dir | Path | "/tmp/tts_cache" | 缓存目录 |
| max_text_length | int | 500 | 单次最大字符数 |
| timeout | int | 5 | 转换超时(秒) |

**Loading Source**: config/.env → lib/config.py → AssistantConfig

---

## 6. TextSegment (文本片段)

**Purpose**: 长文本分段后的片段

**Attributes**:
| Field | Type | Description |
|-------|------|-------------|
| text | str | 片段文本 |
| index | int | 片段序号(从0开始) |
| total | int | 总片段数 |
| is_last | bool | 是否最后一个片段 |

**Segmentation Rules**:
- 按句号、问号、感叹号分割
- 单个片段不超过200字符
- 保持语义完整性(不在词语中间断开)

**Example**:
```python
segments = [
    TextSegment("这是第一句话。", 0, 2, False),
    TextSegment("这是第二句话。", 1, 2, True)
]
```

---

## Entity Relationships Diagram

```mermaid
graph TD
    A[TTSRequest] -->|processed by| B[TextPreprocessor]
    B -->|generates| C[TextSegment]
    C -->|sent to| D[TTSEngine]
    D -->|produces| E[AudioData]
    E -->|cached in| F[TTSCache]
    E -->|played by| G[AudioPlayer]
    G -->|updates| H[PlaybackState]
    I[TTSConfig] -.->|configures| D
    I -.->|configures| F
```

---

## Data Flow

### Normal Flow (正常流程):
1. User input → `TTSRequest` created
2. `TextPreprocessor` normalizes text → `TextSegment[]`
3. Check `TTSCache` for existing audio
4. If miss: `TTSEngine` converts → `AudioData`
5. Save to `TTSCache`
6. `AudioPlayer` plays audio
7. `PlaybackState` updated to PLAYING

### Error Flow (错误流程):
1. TTS conversion fails → `PlaybackState` = ERROR
2. Trigger fallback engine
3. If fallback succeeds → continue normal flow
4. If fallback fails → log error, notify user

---

## Persistence

| Entity | Persistent? | Storage |
|--------|-------------|---------|
| TTSRequest | ❌ Transient | Memory only |
| AudioData | ❌ Transient | Temp files |
| PlaybackState | ❌ Transient | Memory only |
| TTSCache | ✅ Semi-persistent | Disk (7 days) |
| TTSConfig | ✅ Persistent | .env file |
| TextSegment | ❌ Transient | Memory only |

---

## Performance Considerations

**Memory**:
- In-memory queue size: Max 10 TTSRequest objects
- Audio buffer: Stream chunks to avoid loading full file

**Disk**:
- Cache directory cleanup: Weekly cron job
- Max cache size: 50MB (auto-purge oldest)

**Concurrency**:
- Single TTS conversion at a time (async queue)
- Playback in dedicated thread

---

## Validation Rules Summary

| Entity | Rule | Enforcement Point |
|--------|------|-------------------|
| TTSRequest | text non-empty | TTSService constructor |
| TTSRequest | speed in [0.5, 2.0] | Config validation |
| AudioData | file_path exists | AudioPlayer.load() |
| TTSCache | file size < 5MB | Cache manager |
| TTSConfig | engine in valid list | Config loader |

---

## Next Steps

✅ Data Model Complete - Proceed to:
- Create interface contracts (contracts/tts_engine.py)
- Write quickstart guide (quickstart.md)
- Update agent context with entities
