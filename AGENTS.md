# miniSpeaker — Agent Guide

Raspberry Pi voice assistant for children. Architecture: user starts an explicit session → mic audio streams to cloud ASR → final transcript triggers LLM → TTS plays audio → loops. No wake-word, no local VAD.

## Commands

```bash
# Tests
pytest tests/unit/

# Run locally (mock ASR + edge-tts)
source .venv/bin/activate
python src/main.py --config config/.env.macbook

# Run with real DashScope ASR
export DASHSCOPE_API_KEY=your-key
python src/main.py --config config/.env.macbook

# Lint / type check
black src/
pylint src/
mypy src/
```

## Virtual Environment

`python -m venv` fails with the uv-managed interpreter on this machine. Use:

```bash
uv venv --seed --python /Users/piase/.local/bin/python3 .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Architecture

```
drivers/     — hardware abstraction (mic recording, playback, AEC)
services/    — business logic (session orchestration, ASR, LLM, TTS)
lib/         — utilities (config, data models, exceptions, logging, filters)
main.py      — entry point: parses args, wires components, starts session
config/      — .env files (.env = Pi, .env.macbook = local dev, .env.example = template)
```

Key files:
- `src/services/realtime_session.py` — core session state machine (`SessionPlaybackState` enum)
- `src/lib/config.py` — `AssistantConfig` dataclass; all defaults + `from_env()` + validation
- `src/lib/data_models.py` — `Message`, `Conversation`, `TranscriptionResult`, etc.
- `src/lib/exceptions.py` — `VoiceAssistantError` base + subclasses (`ConfigurationError`, `LLMError`, …)

## Pluggable Services

| Role | Classes |
|---|---|
| ASR client | `MockRealtimeTranscriptionClient`, `DashScopeRealtimeTranscriptionClient` |
| TTS engine | `EdgeTTSEngine` (fallback), `DashScopeTTSEngine` (default, streaming) |
| Audio recorder | `SoundDeviceRecorder`, `MockAudioRecorder`, `MacOSVoiceProcessingRecorder` |

Default provider selection is config-driven: `REALTIME_PROVIDER` and `TTS_ENGINE` env vars.

## Conventions

- **Logging**: `logger = get_logger(__name__)` at module level. Rotating file handler (10 MB × 5). Console → INFO, file → `LOG_LEVEL`.
- **Config**: Dataclass with `from_env()` classmethod, `__post_init__` validation, auto-creates dirs.
- **Errors**: Raise from the custom hierarchy in `lib/exceptions.py`, not bare `Exception`.
- **Threading**: `threading.RLock()` for shared state; `queue.Queue` for turn processing; condition variables for sync.
- **Audio format**: 16 kHz / mono / int16 PCM — hardcoded DashScope requirement.
- **TTS cache**: keyed by hash(text + voice + model), default dir `/tmp/tts_cache`.

## Configuration

Required env vars:
- `DEEPSEEK_API_KEY` — LLM (OpenAI-compatible, used internally as `openai_api_key`)
- `DASHSCOPE_API_KEY` — required when `REALTIME_PROVIDER=dashscope` or `TTS_ENGINE=dashscope`

MacBook local config (`config/.env.macbook`) uses `REALTIME_PROVIDER=mock`, `TTS_ENGINE=edge-tts`, empty `AUDIO_OUTPUT_DEVICE`.

## Known Gotchas

- If `AUDIO_OUTPUT_DEVICE` is a Pi PulseAudio device on macOS, `pygame` fails: `Audio target 'pulseaudio' not available`.
- `ffprobe` not installed on this MacBook → `pydub` warns on audio metadata; playback still works.
- Only **final** ASR transcripts trigger LLM/TTS; partial transcripts are UI-only.
- `REALTIME_PROVIDER=placeholder` (default) errors at runtime; set to `mock` for local testing.
