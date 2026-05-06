# Data Model: Voice Assistant

**Feature**: 001-voice-assistant  
**Phase**: 1 - Design & Contracts  
**Purpose**: 定义核心数据实体、关系和验证规则

本文档定义语音助手系统的核心数据模型，遵循项目宪章的模块化和复用性原则。

---

## Core Entities

### 1. WakeWordEvent (唤醒事件)

**Purpose**: 表示一次唤醒词检测事件

**Fields**:
```python
@dataclass
class WakeWordEvent:
    """唤醒词检测事件"""
    timestamp: datetime          # 检测时间戳
    keyword: str                 # 检测到的唤醒词（如"豆包"）
    confidence: float            # 置信度 (0.0-1.0)
    audio_snippet: Optional[bytes]  # 音频片段（可选）
    detector_name: str           # 检测器名称（如"porcupine"）
```

**Validation**:
- `confidence`: 必须在0.0-1.0之间
- `keyword`: 非空字符串
- `timestamp`: 不能为未来时间

**Usage**:
```python
event = WakeWordEvent(
    timestamp=datetime.now(),
    keyword="豆包",
    confidence=0.95,
    audio_snippet=None,
    detector_name="porcupine"
)
```

---

### 2. AudioRecording (录音记录)

**Purpose**: 表示一次音频录制

**Fields**:
```python
@dataclass
class AudioRecording:
    """音频录制记录"""
    id: str                      # 唯一ID (UUID)
    audio_data: np.ndarray       # 音频数据 (NumPy数组)
    duration: float              # 时长（秒）
    sample_rate: int             # 采样率（Hz，默认16000）
    channels: int                # 声道数（默认1-单声道）
    format: str                  # 音频格式（如"int16"）
    file_path: Optional[str]     # 保存路径（如已保存）
    timestamp: datetime          # 录制时间戳
```

**Validation**:
- `duration`: > 0且 ≤ 30秒（配置上限）
- `sample_rate`: 通常16000 Hz（Whisper要求）
- `channels`: 通常1（单声道）
- `audio_data`: 非空NumPy数组

**Methods**:
```python
def save_to_file(self, directory: str) -> str:
    """保存为WAV文件，返回文件路径"""
    
def get_file_size(self) -> int:
    """获取音频数据大小（字节）"""
```

**Usage**:
```python
recording = AudioRecording(
    id=str(uuid.uuid4()),
    audio_data=audio_array,
    duration=5.3,
    sample_rate=16000,
    channels=1,
    format="int16",
    file_path=None,
    timestamp=datetime.now()
)
file_path = recording.save_to_file("logs/audio")
```

---

### 3. TranscriptionResult (语音识别结果)

**Purpose**: 表示语音转文本的识别结果

**Fields**:
```python
@dataclass
class TranscriptionResult:
    """语音识别结果"""
    text: str                    # 识别出的文本
    confidence: Optional[float]  # 置信度（如果支持）
    language: str                # 语言代码（如"zh"）
    audio_id: str                # 关联的音频ID
    timestamp: datetime          # 识别完成时间
    processing_time: float       # 处理耗时（秒）
    recognizer: str              # 识别器名称（如"whisper-cpp"）
```

**Validation**:
- `text`: 非空字符串（识别失败时可为空并标记错误）
- `processing_time`: > 0
- `audio_id`: 必须对应有效的AudioRecording

**Usage**:
```python
result = TranscriptionResult(
    text="今天天气怎么样",
    confidence=None,  # whisper.cpp不提供
    language="zh",
    audio_id=recording.id,
    timestamp=datetime.now(),
    processing_time=5.8,
    recognizer="whisper-cpp-base"
)
```

---

### 4. Message (对话消息)

**Purpose**: 表示对话中的单条消息（用户或助手）

**Fields**:
```python
@dataclass
class Message:
    """对话消息"""
    role: str                    # "user" | "assistant" | "system"
    content: str                 # 消息内容
    timestamp: datetime          # 消息时间戳
    metadata: Optional[dict]     # 额外元数据（可选）
```

**Validation**:
- `role`: 必须是 "user", "assistant", 或 "system"
- `content`: 非空字符串

**Usage**:
```python
user_msg = Message(
    role="user",
    content="今天天气怎么样",
    timestamp=datetime.now(),
    metadata={"audio_id": "abc-123"}
)

assistant_msg = Message(
    role="assistant",
    content="今天天气晴朗，温度25度。",
    timestamp=datetime.now(),
    metadata={"model": "deepseek-chat", "tokens": 15}
)
```

---

### 5. Conversation (对话会话)

**Purpose**: 表示一次完整的对话会话，包含多轮交互

**Fields**:
```python
@dataclass
class Conversation:
    """对话会话"""
    id: str                      # 会话ID (UUID)
    messages: List[Message]      # 消息列表
    created_at: datetime         # 创建时间
    updated_at: datetime         # 最后更新时间
    max_history: int = 10        # 最大历史轮数
```

**Validation**:
- `messages`: 至少包含system消息
- `max_history`: > 0

**Methods**:
```python
def add_message(self, message: Message):
    """添加消息并更新时间戳"""
    
def get_api_messages(self) -> List[dict]:
    """获取用于API调用的消息列表（OpenAI格式）"""
    
def trim_history(self):
    """修剪历史，保留最近N轮对话"""
    
def clear_history(self):
    """清空对话历史（保留system消息）"""
    
def get_context_length(self) -> int:
    """估算上下文长度（token数）"""
```

**Usage**:
```python
conversation = Conversation(
    id=str(uuid.uuid4()),
    messages=[
        Message(role="system", content="你是一个有用的语音助手", timestamp=datetime.now())
    ],
    created_at=datetime.now(),
    updated_at=datetime.now(),
    max_history=10
)

conversation.add_message(user_msg)
conversation.add_message(assistant_msg)
```

---

### 6. VoiceInteraction (语音交互)

**Purpose**: 表示一次完整的语音交互流程

**Fields**:
```python
@dataclass
class VoiceInteraction:
    """完整的语音交互"""
    id: str                               # 交互ID (UUID)
    wake_event: WakeWordEvent             # 唤醒事件
    recording: AudioRecording             # 录音记录
    transcription: TranscriptionResult    # 识别结果
    user_message: Message                 # 用户消息
    assistant_message: Message            # 助手回复
    total_duration: float                 # 总耗时（秒）
    timestamp: datetime                   # 交互开始时间
    status: str                           # "success" | "failed" | "timeout"
    error_message: Optional[str]          # 错误信息（如果失败）
```

**Validation**:
- `status`: 必须是 "success", "failed", 或 "timeout"
- `total_duration`: > 0
- 如果`status == "failed"`, `error_message`不能为空

**Usage**:
```python
interaction = VoiceInteraction(
    id=str(uuid.uuid4()),
    wake_event=wake_event,
    recording=recording,
    transcription=transcription_result,
    user_message=user_msg,
    assistant_message=assistant_msg,
    total_duration=12.5,
    timestamp=datetime.now(),
    status="success",
    error_message=None
)
```

---

### 7. ConversationLog (对话日志记录)

**Purpose**: 用于持久化保存的对话日志（JSON格式）

**Fields**:
```python
@dataclass
class ConversationLog:
    """对话日志记录（用于文件保存）"""
    interaction_id: str          # VoiceInteraction ID
    timestamp: str               # ISO格式时间戳
    user_input: str              # 用户输入文本
    assistant_reply: str         # 助手回复文本
    audio_file: str              # 音频文件路径
    duration: float              # 交互总耗时
    status: str                  # 状态
    metadata: dict               # 额外信息
```

**JSON Schema**:
```json
{
  "interaction_id": "uuid-string",
  "timestamp": "2025-11-26T10:30:00Z",
  "user_input": "今天天气怎么样",
  "assistant_reply": "今天天气晴朗，温度25度。",
  "audio_file": "logs/audio/2025-11-26_103000_abc123.wav",
  "duration": 12.5,
  "status": "success",
  "metadata": {
    "wake_confidence": 0.95,
    "transcription_time": 5.8,
    "llm_time": 2.3,
    "model": "deepseek-chat"
  }
}
```

**Usage**:
```python
log = ConversationLog.from_interaction(interaction)
log.save_to_json("logs/conversations.json")  # 追加到日志文件
```

---

### 8. AssistantConfig (系统配置)

**Purpose**: 系统配置参数（从.env加载）

**Fields**:
```python
@dataclass
class AssistantConfig:
    """系统配置"""
    # API配置
    openai_api_key: str
    openai_api_base: str
    openai_model: str
    
    # Whisper配置
    whisper_cpp_path: str
    whisper_model_path: str
    whisper_language: str
    whisper_threads: int
    
    # 唤醒词配置
    wake_word: str
    wake_word_sensitivity: float
    porcupine_access_key: Optional[str]
    porcupine_model_path: Optional[str]
    
    # 音频配置
    audio_sample_rate: int
    audio_channels: int
    max_recording_duration: float
    silence_threshold: float
    
    # 对话配置
    max_conversation_history: int
    
    # 日志配置
    log_level: str
    log_file_path: str
    conversation_log_path: str
    audio_save_path: str
    log_max_size_mb: int
    
    # 系统配置
    cpu_limit_percent: int
    memory_limit_mb: int
```

**Validation**:
- 所有路径字段：必须是有效路径
- `wake_word_sensitivity`: 0.0-1.0
- `max_recording_duration`: > 0
- `max_conversation_history`: > 0

**Loading**:
```python
@classmethod
def from_env(cls) -> 'AssistantConfig':
    """从.env文件加载配置"""
    load_dotenv()
    return cls(
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_api_base=os.getenv("OPENAI_API_BASE"),
        # ... 其他字段
    )
```

---

## Entity Relationships

```mermaid
graph TD
    WakeWordEvent -->|触发| VoiceInteraction
    AudioRecording -->|属于| VoiceInteraction
    TranscriptionResult -->|引用| AudioRecording
    TranscriptionResult -->|生成| Message[User Message]
    Message -->|添加到| Conversation
    VoiceInteraction -->|包含| Message
    VoiceInteraction -->|保存为| ConversationLog
    Conversation -->|使用| AssistantConfig
```

**关系说明**:
1. **WakeWordEvent → VoiceInteraction**: 唤醒事件触发一次交互
2. **AudioRecording → VoiceInteraction**: 每次交互包含一次录音
3. **TranscriptionResult → AudioRecording**: 识别结果引用音频ID
4. **Message → Conversation**: 消息添加到对话会话中
5. **VoiceInteraction → ConversationLog**: 交互完成后保存为日志记录

---

## State Transitions

### VoiceInteraction生命周期

```mermaid
stateDiagram-v2
    [*] --> Waiting: 启动系统
    Waiting --> Awake: 检测到唤醒词
    Awake --> Recording: 开始录音
    Recording --> Processing: 停顿检测/超时
    Processing --> Transcribing: 语音识别
    Transcribing --> LLMCall: 调用大模型
    LLMCall --> DisplayResult: 显示回答
    DisplayResult --> Logging: 保存日志
    Logging --> Waiting: 完成，返回待机
    
    Recording --> Failed: 录音失败
    Transcribing --> Failed: 识别失败
    LLMCall --> Failed: API失败
    Failed --> Waiting: 错误处理后返回
```

**状态说明**:
- **Waiting**: 待机，监听唤醒词
- **Awake**: 已唤醒，等待用户说话
- **Recording**: 正在录音
- **Processing**: 处理中（停顿检测）
- **Transcribing**: 语音识别中
- **LLMCall**: 调用大模型
- **DisplayResult**: 显示结果
- **Logging**: 保存日志
- **Failed**: 失败状态（错误处理）

---

## Validation Rules

### 全局规则
1. **时间戳**: 所有时间戳使用UTC时区
2. **ID生成**: 使用UUID4生成唯一ID
3. **字符串**: 非空验证，去除首尾空格
4. **数值范围**: 置信度0.0-1.0, 时长>0

### 业务规则
1. **录音时长**: 必须 ≤ `max_recording_duration`（默认30秒）
2. **对话历史**: 自动修剪，保留最近`max_conversation_history`轮
3. **日志轮转**: 日志文件超过`log_max_size_mb`自动创建新文件
4. **错误重试**: API调用失败最多重试3次

---

## Data Flow Example

完整的数据流示例：

```python
# 1. 检测唤醒词
wake_event = WakeWordEvent(
    timestamp=datetime.now(),
    keyword="豆包",
    confidence=0.95,
    audio_snippet=None,
    detector_name="porcupine"
)

# 2. 录音
recording = AudioRecording(
    id=str(uuid.uuid4()),
    audio_data=recorded_audio,
    duration=5.3,
    sample_rate=16000,
    channels=1,
    format="int16",
    file_path=None,
    timestamp=datetime.now()
)
file_path = recording.save_to_file("logs/audio")

# 3. 语音识别
transcription = TranscriptionResult(
    text="今天天气怎么样",
    confidence=None,
    language="zh",
    audio_id=recording.id,
    timestamp=datetime.now(),
    processing_time=5.8,
    recognizer="whisper-cpp-base"
)

# 4. 创建用户消息
user_msg = Message(
    role="user",
    content=transcription.text,
    timestamp=datetime.now(),
    metadata={"audio_id": recording.id}
)

# 5. 调用LLM获取回复
# ... (API调用逻辑)

# 6. 创建助手消息
assistant_msg = Message(
    role="assistant",
    content="今天天气晴朗，温度25度。",
    timestamp=datetime.now(),
    metadata={"model": "deepseek-chat", "tokens": 15}
)

# 7. 添加到对话
conversation.add_message(user_msg)
conversation.add_message(assistant_msg)

# 8. 创建交互记录
interaction = VoiceInteraction(
    id=str(uuid.uuid4()),
    wake_event=wake_event,
    recording=recording,
    transcription=transcription,
    user_message=user_msg,
    assistant_message=assistant_msg,
    total_duration=12.5,
    timestamp=wake_event.timestamp,
    status="success",
    error_message=None
)

# 9. 保存日志
log = ConversationLog.from_interaction(interaction)
log.save_to_json("logs/conversations.json")
```

---

## Notes

- 所有数据类使用`@dataclass`装饰器（Python 3.7+）
- 时间使用`datetime`对象，序列化为ISO 8601格式
- 音频数据使用NumPy数组存储（内存中），保存为WAV文件（磁盘）
- 日志文件使用JSON Lines格式（每行一个JSON对象），便于追加和解析
- 配置使用环境变量（`.env`文件），遵循12-factor app原则
