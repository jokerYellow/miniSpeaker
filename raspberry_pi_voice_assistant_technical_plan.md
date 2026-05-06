# 树莓派语音助手技术方案 Plan

## 1. 项目目标

构建一个以树莓派为核心运行时的语音助手系统，支持通过 openclaw 开启 / 关闭对话模式，树莓派负责实时会话主控、音频采集、状态机、大模型调用、工具执行和音频播放。

系统支持两类语音能力后端：

```text
1. MacBook 本地 Apple STT/TTS：MacBook 在线时优先使用
2. 阿里 Qwen-ASR-Realtime 云端 ASR：MacBook 不在线时由树莓派直接调用，作为独立兜底方案
```

最终目标：

```text
openclaw 只负责对话开关
树莓派是 Voice Agent Runtime
MacBook 是可选 Local Speech Accelerator
阿里 Qwen-ASR-Realtime 是树莓派端云端 STT fallback
远端大模型是语义理解和任务规划大脑
```

---

## 2. 设计原则

### 2.1 openclaw 不进入实时链路

openclaw 启动较慢，因此只负责：

```text
start_conversation
stop_conversation
```

不负责：

```text
STT
TTS
LLM 调用
工具调用
每轮对话调度
实时流转发
播放打断
```

---

### 2.2 树莓派负责主控

树莓派不是单纯收音端，而是整个语音助手的边缘运行时：

```text
状态机
音频采集
STT Provider 路由
LLM 请求
工具调用
TTS Provider 路由
音频播放
播放打断
错误恢复
```

---

### 2.3 MacBook 是可选增强，不是单点依赖

MacBook 在线时提供更低成本的 Apple STT/TTS 服务。

MacBook 不在线时，系统仍可继续工作：

```text
STT：树莓派直接调用 Aliyun Qwen-ASR-Realtime
TTS：树莓派调用云端 TTS / 本地简易 TTS fallback
LLM：树莓派直接调用远端大模型
```

---

### 2.4 STT/TTS 必须 Provider 化

树莓派不能把 STT/TTS 写死为某一个服务。

需要抽象：

```text
STTProvider
TTSProvider
```

这样后续可以无缝切换：

```text
Apple Speech
Aliyun Qwen-ASR-Realtime
Azure Speech
Deepgram
本地 Whisper
Apple say
Azure TTS
Edge TTS
本地 Piper
```

---

### 2.5 第一版优先稳定，后续再做自然交互

第一版目标是稳定跑通闭环：

```text
start → listen → STT → LLM → TTS → play → listen → stop
```

第二阶段再做：

```text
播放打断
流式 LLM
流式 TTS
AEC 回声消除
多设备支持
```

---

## 3. 总体架构

```text
┌──────────────────────────────┐
│ openclaw                      │
├──────────────────────────────┤
│ start conversation             │
│ stop conversation              │
└───────────────┬──────────────┘
                │ HTTP
                ↓
┌────────────────────────────────────────────┐
│ Raspberry Pi Voice Agent Runtime            │
├────────────────────────────────────────────┤
│ Conversation State Machine                  │
│ Audio Capture                               │
│ Interrupt Detector                          │
│ STT Router                                  │
│   ├── MacBook Apple STT Provider             │
│   └── Aliyun Qwen-ASR-Realtime Provider      │
│ Remote LLM Client                           │
│ Tool Router                                 │
│ TTS Router                                  │
│   ├── MacBook Apple TTS Provider             │
│   └── Cloud / Local TTS Fallback             │
│ Audio Player                                │
│ Session / Turn Manager                      │
└──────────────┬─────────────────┬───────────┘
               │                 │
               │ LAN WebSocket   │ Internet WebSocket / HTTPS
               ↓                 ↓
┌──────────────────────────┐   ┌──────────────────────────────┐
│ MacBook Speech Service    │   │ Aliyun Qwen-ASR-Realtime      │
├──────────────────────────┤   ├──────────────────────────────┤
│ Apple Speech STT          │   │ Realtime ASR                  │
│ Apple say / AVSpeech TTS  │   │ WebSocket Audio Streaming     │
│ Health Check              │   │ Partial / Final Transcription │
└──────────────────────────┘   └──────────────────────────────┘
               │
               │ HTTPS
               ↓
┌──────────────────────────────┐
│ Remote LLM                    │
├──────────────────────────────┤
│ Intent Understanding          │
│ Function Calling              │
│ Reply Generation              │
│ Context Reasoning             │
└──────────────────────────────┘
```

---

## 4. 端到端流程

### 4.1 MacBook 在线流程

```text
openclaw start
  ↓
树莓派进入 LISTENING
  ↓
树莓派检测 MacBook health 可用
  ↓
STT Router 选择 MacBookAppleSTTProvider
  ↓
TTS Router 选择 MacBookAppleTTSProvider
  ↓
树莓派采集麦克风 PCM
  ↓
WebSocket 发送到 MacBook
  ↓
MacBook Apple Speech 返回 stt_final
  ↓
树莓派调用远端大模型
  ↓
树莓派执行 tool_calls
  ↓
树莓派请求 MacBook TTS
  ↓
MacBook 生成语音
  ↓
树莓派播放
  ↓
回到 LISTENING
```

---

### 4.2 MacBook 不在线流程

```text
openclaw start
  ↓
树莓派进入 LISTENING
  ↓
树莓派检测 MacBook health 不可用
  ↓
STT Router 选择 AliyunQwenASRRealtimeProvider
  ↓
TTS Router 选择 CloudTTSProvider / LocalTTSProvider
  ↓
树莓派采集麦克风 PCM
  ↓
树莓派直接 WebSocket 推送到阿里 Qwen-ASR-Realtime
  ↓
阿里返回 stt_final
  ↓
树莓派调用远端大模型
  ↓
树莓派执行 tool_calls
  ↓
树莓派调用 TTS fallback
  ↓
树莓派播放
  ↓
回到 LISTENING
```

---

### 4.3 播放过程中用户打断流程

```text
树莓派处于 SPEAKING
  ↓
Audio Player 正在播放 TTS
  ↓
Interrupt Detector 仍然监听麦克风
  ↓
检测到用户打断
  ↓
停止播放
  ↓
取消当前 turn 的 LLM/TTS 任务
  ↓
清空播放队列
  ↓
进入 RECORDING
  ↓
重新识别用户新指令
```

---

## 5. 核心模块拆分

### 5.1 树莓派项目结构

```text
pi-voice-agent/
  app/
    main.py
    config.py
    logger.py

    api/
      openclaw_api.py
      status_api.py

    audio/
      audio_capture.py
      audio_player.py
      audio_format.py
      interrupt_detector.py
      vad.py

    state/
      state_machine.py
      session_manager.py
      turn_manager.py

    stt/
      base.py
      stt_router.py
      macbook_apple_stt.py
      aliyun_qwen_asr.py

    tts/
      base.py
      tts_router.py
      macbook_apple_tts.py
      cloud_tts.py
      local_tts.py

    llm/
      llm_client.py
      prompt_builder.py
      tool_schema.py

    tools/
      tool_router.py
      mqtt_tool.py
      home_assistant_tool.py
      gpio_tool.py
      local_script_tool.py
      timer_tool.py

    protocol/
      macbook_protocol.py
      aliyun_protocol.py
      events.py

  config.yaml
  requirements.txt
  systemd/
    voice-agent.service
```

---

### 5.2 openclaw_api.py

负责提供 openclaw 调用的 HTTP 接口：

```text
POST /conversation/start
POST /conversation/stop
GET /conversation/status
```

接口行为：

```text
/start：从 IDLE 切到 STARTING / LISTENING
/stop：任意状态切到 IDLE，并停止录音、播放、STT、TTS、LLM 当前任务
/status：返回当前 state、provider、session_id、turn_id、错误信息
```

---

### 5.3 StateMachine

负责统一状态切换。

状态定义：

```python
class VoiceState:
    IDLE = "idle"
    STARTING = "starting"
    LISTENING = "listening"
    RECORDING = "recording"
    STT_PROCESSING = "stt_processing"
    LLM_PROCESSING = "llm_processing"
    TOOL_EXECUTING = "tool_executing"
    TTS_PROCESSING = "tts_processing"
    SPEAKING = "speaking"
    INTERRUPTED = "interrupted"
    ERROR = "error"
```

核心规则：

```text
IDLE：不采集、不上传、不播放。
LISTENING：等待用户说话，可以持续流式上传或等待 speech_start。
RECORDING：正在收集当前 utterance。
STT_PROCESSING：等待 STT final。
LLM_PROCESSING：等待远端大模型回复。
TOOL_EXECUTING：执行工具调用。
TTS_PROCESSING：等待 TTS 音频。
SPEAKING：播放回复，同时开启 interrupt monitor。
INTERRUPTED：取消当前 turn，准备进入新一轮 RECORDING。
ERROR：记录错误并尝试恢复或回到 IDLE。
```

---

### 5.4 SessionManager / TurnManager

每次 openclaw start 创建一个 session：

```json
{
  "session_id": "sess_20260101_001",
  "device_id": "pi_living_room",
  "started_at": 1760000000,
  "stt_provider": "macbook_apple_stt",
  "tts_provider": "macbook_apple_tts"
}
```

每一轮用户输入创建一个 turn：

```json
{
  "turn_id": "turn_001",
  "session_id": "sess_20260101_001",
  "state": "llm_processing",
  "user_text": "把客厅灯打开",
  "assistant_text": null,
  "cancelled": false
}
```

打断时：

```text
cancel current turn
discard old LLM/TTS result
create new turn
```

所有异步任务必须检查 `turn_id` 是否仍然有效。

---

## 6. STT Provider 设计

### 6.1 统一接口

```python
class STTProvider:
    name: str

    async def health_check(self) -> bool:
        pass

    async def start_session(self, config: dict):
        pass

    async def send_audio_frame(self, frame: bytes):
        pass

    async def recv_event(self) -> dict:
        pass

    async def end_utterance(self):
        pass

    async def close(self):
        pass
```

统一事件：

```json
{
  "type": "stt_partial",
  "text": "把客厅灯",
  "turn_id": "turn_001"
}
```

```json
{
  "type": "stt_final",
  "text": "把客厅灯打开",
  "turn_id": "turn_001"
}
```

---

### 6.2 STT Router

Provider 选择策略：

```text
1. 如果配置为 macbook_only，只用 MacBook。
2. 如果配置为 aliyun_only，只用阿里。
3. 如果配置为 auto：
   - 先 health_check MacBook
   - 可用则用 MacBookAppleSTTProvider
   - 不可用则用 AliyunQwenASRRealtimeProvider
4. 对话过程中 provider 失败：
   - 当前 utterance 失败则重试一次
   - MacBook 失败可降级阿里
   - 阿里失败进入 ERROR 或提示用户
```

伪代码：

```python
async def select_stt_provider():
    if config.stt.mode == "macbook_only":
        return macbook_stt

    if config.stt.mode == "aliyun_only":
        return aliyun_stt

    if await macbook_stt.health_check(timeout=0.5):
        return macbook_stt

    return aliyun_stt
```

---

### 6.3 MacBookAppleSTTProvider

树莓派通过局域网 WebSocket 连接 MacBook：

```text
ws://macbook.local:7070/voice
```

Session 初始化：

```json
{
  "type": "session_start",
  "device_id": "pi_living_room",
  "sample_rate": 16000,
  "channels": 1,
  "format": "pcm_s16le",
  "frame_ms": 100,
  "language": "zh-CN"
}
```

音频帧：

```text
binary frame: PCM 16kHz mono int16 little-endian
```

MacBook 返回：

```json
{
  "type": "stt_final",
  "utterance_id": "utt_001",
  "text": "把客厅灯打开"
}
```

---

### 6.4 AliyunQwenASRRealtimeProvider

树莓派直接连接阿里 DashScope Realtime WebSocket。

建议模式：

```text
V1：manual mode，由树莓派控制 utterance 开始和结束
V2：vad mode，由云端自动 endpointing
```

树莓派内部统一音频格式：

```text
sample_rate: 16000
channels: 1
format: pcm_s16le
frame_ms: 100
```

推荐安全策略：

```text
DASHSCOPE_API_KEY 不写代码
使用环境变量
使用 systemd EnvironmentFile
设置阿里云用量告警
设置每日预算
限制 key 权限
```

---

## 7. TTS Provider 设计

### 7.1 统一接口

```python
class TTSProvider:
    name: str

    async def health_check(self) -> bool:
        pass

    async def synthesize(self, text: str, config: dict) -> "AudioResult":
        pass

    async def cancel(self, turn_id: str):
        pass
```

返回：

```python
class AudioResult:
    format: str
    sample_rate: int
    channels: int
    file_path: str | None
    stream: AsyncIterator[bytes] | None
```

---

### 7.2 TTS Router

选择策略：

```text
MacBook 在线：优先 MacBookAppleTTSProvider
MacBook 不在线：使用 CloudTTSProvider / LocalTTSProvider
如果云端 TTS 不可用：使用本地简易 TTS 或只输出文本日志
```

推荐顺序：

```text
1. macbook_apple_tts
2. aliyun_tts / azure_tts / edge_tts
3. local_tts
```

---

### 7.3 MacBookAppleTTSProvider

第一版使用：

```bash
say -v Ting-Ting -o reply.aiff "好的，已帮你打开客厅灯。"
afconvert reply.aiff reply.wav -f WAVE -d LEI16@16000
```

MacBook 返回：

```json
{
  "type": "tts_audio_url",
  "url": "http://macbook.local:7071/audio/reply_001.wav"
}
```

树莓派下载后播放。

第二版再升级为 AVSpeechSynthesizer buffer 流式返回。

---

## 8. 音频协议与格式

### 8.1 统一采集格式

树莓派内部统一使用：

```text
sample_rate: 16000 Hz
channels: 1
sample_format: signed 16-bit little-endian PCM
frame_ms: 100ms
frame_size: 3200 bytes
```

计算：

```text
16000 samples/s × 0.1s × 2 bytes = 3200 bytes
```

后续优化：

```text
frame_ms: 20ms → 640 bytes
frame_ms: 30ms → 960 bytes
```

---

### 8.2 MacBook WebSocket 协议

```text
ws://macbook.local:7070/voice
```

消息类型：

```text
session_start
session_ready
audio_frame binary
stt_partial
stt_final
tts_request
tts_audio_url
tts_start
tts_binary_frame
tts_end
error
```

---

### 8.3 Provider 事件统一化

无论底层是 MacBook 还是阿里，树莓派内部统一处理：

```python
@dataclass
class STTEvent:
    type: Literal["partial", "final", "error"]
    text: str | None
    provider: str
    turn_id: str
    raw: dict | None
```

这样状态机不关心底层协议。

---

## 9. 播放打断设计

### 9.1 目标

支持用户在助手播放过程中插话：

```text
助手：好的，我来为你介绍今天的天气——
用户：不用了，打开灯
助手立刻停止播报，进入新一轮识别
```

---

### 9.2 分阶段实现

#### V1：不支持语音打断

```text
SPEAKING 状态暂停上传音频
播放结束后恢复 LISTENING
```

适合最小闭环。

---

#### V1.5：支持开关打断

```text
用户按开关 / openclaw stop / app 按钮
  ↓
停止当前播放
取消当前 turn
清空 TTS 队列
切回 LISTENING 或 IDLE
```

这是最稳定的打断方式。

---

#### V2：支持轻量语音打断

播放期间不把音频送去完整 STT，只做本地 interrupt detection。

```text
SPEAKING
  ↓
麦克风仍然采集
  ↓
InterruptDetector 检测用户是否插话
  ↓
检测到打断
  ↓
停止播放器
取消当前 turn
进入 RECORDING
```

第一版打断检测可用：

```text
能量阈值
连续 300ms - 500ms 超过回声基线
WebRTC VAD
Silero VAD
```

---

#### V3：AEC + 真正 Barge-in

最终产品版：

```text
mic_input = user_voice + assistant_echo
clean_input = AEC(mic_input, playback_reference)
clean_input → VAD/STT
```

可选方案：

```text
WebRTC AEC
SpeexDSP AEC
PulseAudio echo-cancel
PipeWire echo-cancel
```

---

### 9.3 打断时必须取消的任务

打断发生时，需要取消：

```text
当前音频播放
当前 TTS 请求或 TTS stream
当前 LLM stream
当前 tool 执行中可取消任务
当前 turn 的所有异步结果
```

用 `turn_id` 防止旧结果污染新对话。

---

## 10. LLM 与工具调用设计

### 10.1 LLM 请求上下文

树莓派发送给远端大模型：

```json
{
  "session_id": "sess_001",
  "turn_id": "turn_003",
  "user_text": "把客厅灯打开",
  "context": {
    "device_id": "pi_living_room",
    "room": "living_room",
    "conversation_mode": true,
    "stt_provider": "aliyun_qwen_asr_realtime"
  },
  "tools": [
    {
      "name": "control_light",
      "description": "控制灯光开关、亮度和颜色",
      "parameters": {
        "room": "string",
        "action": "on/off",
        "brightness": "number"
      }
    }
  ]
}
```

---

### 10.2 LLM 返回结构

```json
{
  "reply": "好的，已帮你打开客厅灯。",
  "tool_calls": [
    {
      "name": "control_light",
      "arguments": {
        "room": "living_room",
        "action": "on"
      }
    }
  ]
}
```

---

### 10.3 Tool Router

支持工具：

```text
MQTT Tool
Home Assistant Tool
GPIO Tool
HTTP API Tool
Local Script Tool
Timer Tool
Music Tool
Status Tool
```

工具执行策略：

```text
高风险工具需要 confirmation
低风险工具直接执行
工具失败要返回可读错误
工具结果要写入当前 turn
```

---

## 11. 配置文件设计

```yaml
server:
  host: 0.0.0.0
  port: 8080

device:
  device_id: pi_living_room
  room: living_room

audio:
  sample_rate: 16000
  channels: 1
  format: pcm_s16le
  frame_ms: 100
  input_device: default
  output_device: default

stt:
  mode: auto
  primary: macbook_apple
  fallback: aliyun_qwen_asr_realtime

macbook:
  health_url: http://macbook.local:7071/health
  ws_url: ws://macbook.local:7070/voice
  connect_timeout_ms: 500

aliyun_qwen_asr_realtime:
  endpoint: wss://dashscope.aliyuncs.com/api-ws/v1/realtime
  model: qwen-asr-realtime
  api_key_env: DASHSCOPE_API_KEY
  language: zh-CN
  mode: manual
  sample_rate: 16000
  channels: 1
  format: pcm_s16le

tts:
  mode: auto
  primary: macbook_apple
  fallback: cloud_tts

cloud_tts:
  provider: edge_tts
  voice: zh-CN-XiaoxiaoNeural

llm:
  provider: openai_compatible
  base_url: https://api.example.com/v1
  model: your-model-name
  api_key_env: LLM_API_KEY
  timeout_seconds: 30

interrupt:
  enable_voice_interrupt: false
  enable_switch_interrupt: true
  energy_threshold_ratio: 1.8
  min_interrupt_ms: 400
  resume_delay_ms: 300

logging:
  level: INFO
  log_audio_metadata: true
  save_audio_debug: false
```

---

## 12. 部署方案

### 12.1 树莓派依赖

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip ffmpeg alsa-utils portaudio19-dev
```

Python 依赖：

```text
fastapi
uvicorn
websockets
aiohttp
sounddevice
numpy
pydantic
python-dotenv
PyYAML
```

---

### 12.2 systemd 服务

```ini
[Unit]
Description=Raspberry Pi Voice Agent
After=network-online.target sound.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/opt/pi-voice-agent
EnvironmentFile=/etc/voice-agent/env
ExecStart=/opt/pi-voice-agent/.venv/bin/python -m app.main
Restart=always
RestartSec=3
User=pi

[Install]
WantedBy=multi-user.target
```

环境变量：

```bash
# /etc/voice-agent/env
DASHSCOPE_API_KEY=sk-xxxx
LLM_API_KEY=sk-xxxx
```

安全要求：

```text
/etc/voice-agent/env 权限设置为 600
不要提交 .env 到 Git
云服务设置预算和用量告警
```

---

## 13. 可观测性与调试

### 13.1 日志字段

每条关键日志带上：

```text
session_id
turn_id
state
stt_provider
tts_provider
latency_ms
error_code
```

---

### 13.2 延迟埋点

每轮记录：

```text
speech_start_at
speech_end_at
stt_final_at
llm_start_at
llm_done_at
tts_start_at
tts_ready_at
play_start_at
play_done_at
```

计算：

```text
STT 延迟
LLM 延迟
TTS 延迟
端到端延迟
播放打断响应时间
```

---

### 13.3 Debug API

```text
GET /conversation/status
GET /debug/providers
GET /debug/latency
POST /debug/test-stt
POST /debug/test-tts
POST /debug/play-beep
```

---

## 14. 错误处理

### 14.1 MacBook 不可用

```text
health_check 失败
  ↓
切换 Aliyun Qwen-ASR-Realtime
  ↓
日志记录 provider fallback
```

---

### 14.2 阿里 ASR 不可用

```text
重试 1 次
仍失败则提示：语音识别服务暂时不可用
回到 LISTENING 或 ERROR
```

---

### 14.3 LLM 超时

```text
超时 30s
取消 turn
TTS 播放：我刚刚处理超时了，你可以再说一遍
回到 LISTENING
```

---

### 14.4 TTS 失败

```text
优先 fallback provider
仍失败则只记录文本
播放本地错误提示音
回到 LISTENING
```

---

### 14.5 播放设备异常

```text
尝试重置 ALSA / output device
失败则进入 ERROR
/status 返回错误
```

---

## 15. 里程碑计划

### Phase 0：硬件与基础环境

目标：树莓派能录音、播放、提供 HTTP 服务。

任务：

```text
安装系统和依赖
确认麦克风设备
确认扬声器播放
实现 /conversation/status
实现 systemd 启动
```

验收：

```text
arecord 可以录音
aplay 可以播放
HTTP 服务可访问
```

---

### Phase 1：openclaw start/stop + 状态机

目标：openclaw 能控制树莓派进入和退出对话模式。

任务：

```text
实现 /conversation/start
实现 /conversation/stop
实现基础状态机
实现日志和 status API
```

验收：

```text
openclaw start 后 state=LISTENING
openclaw stop 后 state=IDLE
任意状态 stop 都能安全回到 IDLE
```

---

### Phase 2：MacBook STT/TTS 链路

目标：MacBook 在线时完成语音闭环。

任务：

```text
树莓派 WebSocket 连接 MacBook
树莓派发送 PCM 音频
MacBook Apple Speech 返回 stt_final
树莓派调用 LLM
MacBook say/afconvert 生成 wav
树莓派播放 wav
```

验收：

```text
说一句中文，助手能回复并播放
端到端延迟可记录
```

---

### Phase 3：Aliyun Qwen-ASR-Realtime fallback

目标：MacBook 离线时，树莓派直接调用阿里 ASR。

任务：

```text
实现 AliyunQwenASRRealtimeProvider
实现 STT Router auto 选择
实现 MacBook health_check
实现 provider fallback 日志
```

验收：

```text
MacBook 在线：使用 macbook_apple_stt
MacBook 离线：自动切 aliyun_qwen_asr_realtime
两种模式下 LLM 和播放链路一致
```

---

### Phase 4：TTS fallback

目标：MacBook 不在线时，树莓派仍然可以播报。

任务：

```text
实现 CloudTTSProvider 或 LocalTTSProvider
实现 TTS Router
实现 TTS fallback
```

验收：

```text
MacBook 离线时仍可完成 STT → LLM → TTS → 播放
```

---

### Phase 5：工具调用

目标：语音助手可以真正执行任务。

任务：

```text
定义 tool schema
实现 ToolRouter
接入 MQTT / Home Assistant / GPIO / 本地脚本
实现工具结果反馈
```

验收：

```text
用户说“打开客厅灯”可以执行对应工具
失败时有可理解反馈
```

---

### Phase 6：播放打断

目标：支持用户在助手播报时打断。

任务：

```text
实现 switch_interrupt
实现 player.stop
实现 turn cancel
实现 interrupt detector 初版
SPEAKING 状态开启打断监听
```

验收：

```text
播放过程中按开关可立即停止
播放过程中说话可触发停止并进入新一轮识别
旧 turn 的 TTS/LLM 结果不会继续播放
```

---

### Phase 7：体验优化

目标：降低延迟，提高自然度。

任务：

```text
frame_ms 从 100ms 优化到 20ms / 30ms
优化 endpointing 静音阈值
LLM 流式返回
sentence-level TTS
TTS 流式播放
AEC 回声消除实验
多设备支持
Bonjour/mDNS 自动发现 MacBook
```

验收：

```text
端到端响应明显更快
可以自然连续对话
打断更稳定
```

---

## 16. 风险与应对

### 16.1 MacBook 不在线

应对：

```text
STT Router 自动切阿里
TTS Router 自动切云端 / 本地
MacBook 只作为增强服务
```

---

### 16.2 云服务费用失控

应对：

```text
设置每日调用上限
设置预算告警
日志记录 ASR 分钟数和 TTS 字符数
默认优先 MacBook 本地
```

---

### 16.3 播放回声导致误识别

应对：

```text
V1 播放时暂停 STT 上传
V2 播放时只做 interrupt detection
V3 上 AEC
```

---

### 16.4 打断误触发

应对：

```text
先支持开关打断
语音打断增加持续时间阈值
加入回声基线
加入 VAD + 能量双条件
```

---

### 16.5 异步任务结果乱序

应对：

```text
所有任务绑定 turn_id
打断时 cancel turn
旧 turn 结果全部丢弃
```

---

## 17. MVP 最小闭环定义

MVP 不追求所有高级能力，只要完成：

```text
1. openclaw start/stop 控制树莓派
2. 树莓派采集麦克风音频
3. MacBook 在线时走 Apple STT/TTS
4. MacBook 不在线时走 Aliyun Qwen-ASR-Realtime STT
5. 树莓派调用远端大模型
6. 树莓派播放回复
7. 支持 stop 强制中断
8. 有 /status 可查看状态
```

MVP 可以暂不做：

```text
语音打断
AEC
流式 TTS
多树莓派
复杂工具权限
长期记忆
```

---

## 18. 最终结论

本系统的最终形态是：

```text
openclaw：对话模式开关
树莓派：Voice Agent Runtime + STT/TTS Router
MacBook：可选 Local Speech Accelerator
Aliyun Qwen-ASR-Realtime：树莓派端云端 ASR fallback
远端大模型：语义理解和工具规划大脑
```

最重要的工程决策：

```text
1. openclaw 不进入实时链路。
2. 树莓派必须掌握状态机。
3. MacBook 不能成为单点依赖。
4. 阿里 ASR 必须在树莓派端直接接入。
5. STT/TTS 必须 Provider 化。
6. SPEAKING 状态必须预留打断路径。
7. 所有异步任务必须绑定 turn_id。
```

推荐实施顺序：

```text
先跑通稳定闭环，再加 fallback，再加工具，再加打断，最后优化流式和 AEC。
```

