# Agent Environment Notes

## Repository

- Path: `/Users/piase/Documents/code/miniSpeaker`
- Shell: `zsh`
- Date context: `2026-05-07`
- Timezone: `Asia/Shanghai`

## Host Machine

- Hostname: `piasedeMacBook-Pro.local`
- OS: `macOS 26.2`
- Build: `25C56`
- Architecture: `arm64`
- Kernel: `Darwin 25.2.0`

## Python

- System Python: `/usr/bin/python3`
- System Python version: `3.9.6`
- uv-managed Python version: `3.12.11`
- uv version: `0.11.8`

## Virtual Environment

- Project virtual environment: `.venv`
- Creation method:
  ```bash
  uv venv --seed --python /Users/piase/.local/bin/python3 .venv
  ```
- Activation:
  ```bash
  source .venv/bin/activate
  ```
- Note:
  Directly using `python -m venv .venv` with the uv-managed interpreter failed in this environment.
  `uv venv --seed` is the working setup.

## Runtime Configuration

- Raspberry Pi-oriented config: `config/.env`
- MacBook local config: `config/.env.macbook`
- Recommended local startup command:
  ```bash
  source .venv/bin/activate
  python src/main.py --config config/.env.macbook
  ```

## Local Validation Notes

- The MacBook config uses:
  - `REALTIME_PROVIDER=mock`
  - `TTS_ENGINE=edge-tts`
  - empty `AUDIO_OUTPUT_DEVICE`
- For real realtime ASR:
  - install `dashscope` into `.venv`
  - set `DASHSCOPE_API_KEY`
  - `REALTIME_PROVIDER=dashscope`
  - default websocket URL is `wss://dashscope.aliyuncs.com/api-ws/v1/realtime`
  - default model is `qwen3-asr-flash-realtime`
- This setup has been validated to:
  - start the single realtime session entry
  - produce mock realtime transcription
  - call DeepSeek successfully
  - play TTS successfully
  - exit cleanly with `Ctrl+C`

## Known Environment-Specific Caveats

- If `AUDIO_OUTPUT_DEVICE` is set to a Raspberry Pi PulseAudio device on macOS, `pygame` may fail with:
  - `Audio target 'pulseaudio' not available`
- `ffprobe` is not installed by default on this MacBook, so `pydub` may warn when reading audio metadata.
  Playback still works, but duration metadata can fall back to `0.00s`.
