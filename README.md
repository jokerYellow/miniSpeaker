# miniSpeaker

树莓派语音助手项目，当前架构已经收敛为单一“实时会话模式”入口。

## 当前模式

- 用户显式启动一次会话
- 会话期间持续采集麦克风音频
- 音频交给云端实时转录服务
- 稳定文本进入现有 `LLM -> TTS` 回复链路
- 用户通过结束进程显式结束会话

## 已移除的本地能力

- 关键词检测
- 唤醒提示音播放
- 本地 VAD 切句
- FunASR
- whisper.cpp

## 运行

```bash
python src/main.py --config config/.env
```

本地验证可使用：

```bash
python src/main.py --mock --config config/.env
```

`--mock` 会走模拟实时转录客户端，用于验证会话主循环。

## DashScope 实时转录

安装依赖：

```bash
source .venv/bin/activate
python -m pip install -U dashscope
```

配置：

```bash
export DASHSCOPE_API_KEY=your-dashscope-api-key
python src/main.py --config config/.env.macbook
```

默认输入音频格式为 `16kHz / mono / int16 PCM`，当前只消费最终转录结果来触发一次 `LLM -> TTS` 回复。

## TTS

当前默认 TTS 为 DashScope CosyVoice：

- `TTS_ENGINE=dashscope`
- `DASHSCOPE_TTS_MODEL=cosyvoice-v3-flash`
- `TTS_VOICE=longanhuan`

在 DashScope TTS 路径下，LLM 流式输出的文本 chunk 会直接推给语音合成 websocket，边生成边播放；`edge-tts` 代码仍保留，但不再是默认路径。
