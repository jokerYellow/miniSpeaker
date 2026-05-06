# Realtime Session Architecture Review

## Summary

This repository started as a Raspberry Pi wake-word assistant with two entry paths:

- wake word detection via Porcupine
- hands-free VAD dialog mode

The current migration target removes both local trigger models and keeps a single explicit realtime session entry. The retained core is:

- microphone capture
- conversation state management
- LLM response generation
- TTS playback
- file-based logging

## Original Architecture

The previous runtime shape was:

`wake word / hands-free VAD -> local recording -> local ASR -> LLM -> TTS`

Key implementation points:

- `src/main.py` selected between wake-word and hands-free flows
- `src/services/voice_assistant.py` orchestrated both paths
- `src/drivers/wake_word_detector.py` handled Porcupine wake-word detection
- `src/services/funasr_recognizer.py` and `src/services/speech_recognition.py` handled local ASR
- `src/services/handsfree_controller.py` managed VAD-driven dialog state

## Problems In The Previous Shape

- The main orchestrator carried two overlapping runtime modes and too many responsibilities.
- Configuration drift existed between `config/.env`, `config/.env.example`, and `src/lib/config.py`.
- Dependency declarations did not match runtime reality.
- Wake-word, VAD, and local ASR concerns made the runtime harder to evolve toward cloud-first streaming.

## New Target Architecture

The new runtime shape is:

`explicit realtime session start -> continuous audio chunk capture -> cloud realtime transcription -> LLM -> TTS`

Design decisions:

- Keep a single entry path.
- Remove local keyword detection.
- Remove local VAD sentence segmentation.
- Remove local ASR engines and related config.
- Keep the LLM and TTS services separate from realtime transcription.
- Introduce a dedicated realtime transcription client contract before choosing a concrete cloud provider.

## Module Responsibilities After Refactor

- `src/main.py`
  - Parses `--mock` and `--config`
  - Loads config
  - Starts one realtime session
- `src/services/realtime_session.py`
  - Owns the session lifecycle
  - Streams audio chunks to the transcription client
  - Feeds final transcript text into conversation + LLM + TTS
- `src/services/realtime_transcription_client.py`
  - Defines the cloud-facing transcription boundary
  - Provides `dashscope`, `mock`, and `placeholder` implementations
- `src/drivers/audio_recorder.py`
  - Retains microphone capture
  - Adds fixed-size chunk streaming for realtime upload
- `src/services/conversation_manager.py`
  - Retains sliding-window history
- `src/services/llm_client.py`
  - Retains DeepSeek/OpenAI-compatible response generation
- `src/services/tts_service.py`
  - Retains speech synthesis and playback

## Configuration Shape

The new configuration keeps:

- `DEEPSEEK_*`
- `REALTIME_*`
- `AUDIO_*`
- `LOG_*`
- `TTS_*`

The following configuration families are intentionally removed:

- `PORCUPINE_*`
- `HANDSFREE_*`
- `WHISPER_*`
- `FUNASR_*`
- `WAKE_WORD`

## Current Provider Modes

- `REALTIME_PROVIDER=dashscope`
  - DashScope websocket realtime ASR using `qwen3-asr-flash-realtime`
- `REALTIME_PROVIDER=mock`
  - local validation path for the new session loop
- `REALTIME_PROVIDER=placeholder`
  - fail-fast compatibility mode
