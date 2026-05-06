# TTS Voice Playback - Developer Quickstart

**Feature**: TTS 语音播放功能  
**Last Updated**: 2025-11-27  
**Estimated Setup Time**: 15 minutes

## Prerequisites

- Python 3.11+ installed
- Raspberry Pi 4/5 or compatible Linux system
- Bluetooth speaker paired (optional, can use default audio output)
- Internet connection (for Edge-TTS, optional if using Piper-TTS)

---

## 1. Environment Setup (5 minutes)

### Clone and Activate Virtual Environment

```bash
cd /home/yaqinghuang/Documents/assistant

# Activate existing virtual environment
source .venv/bin/activate

# Verify Python version
python --version  # Should be 3.11+
```

### Install TTS Dependencies

```bash
# Install primary TTS engine (Edge-TTS)
pip install edge-tts==6.1.10

# Install audio processing libraries
pip install pydub==0.25.1
pip install pygame==2.5.2

# Optional: Install fallback TTS engine (Piper-TTS)
pip install piper-tts==1.2.0

# Verify installation
python -c "import edge_tts; print('Edge-TTS installed successfully')"
python -c "import pygame; print('Pygame installed successfully')"
```

---

## 2. Configuration (3 minutes)

### Update config/.env

Add the following TTS configuration to your `.env` file:

```bash
# TTS Engine Configuration
TTS_ENGINE=edge-tts
TTS_VOICE=zh-CN-XiaoxiaoNeural
TTS_FALLBACK_ENGINE=piper-tts

# Audio Playback Settings
TTS_SPEED=1.0
TTS_VOLUME=0.8
AUDIO_OUTPUT_DEVICE=bluez_output.50_4F_3B_F3_D2_D3.1  # Your Bluetooth speaker

# TTS Cache Settings
TTS_CACHE_ENABLED=true
TTS_CACHE_DIR=/tmp/tts_cache
TTS_MAX_TEXT_LENGTH=500
TTS_TIMEOUT=5
```

**Note**: Replace `AUDIO_OUTPUT_DEVICE` with your actual audio device ID (find with `pactl list short sinks`).

### Verify Bluetooth Audio (if using Bluetooth speaker)

```bash
# Ensure PulseAudio Bluetooth module is loaded
pactl load-module module-bluetooth-discover

# List audio sinks (find your Bluetooth speaker)
pactl list short sinks

# Set default audio output (optional)
pactl set-default-sink bluez_output.50_4F_3B_F3_D2_D3.1
```

---

## 3. Quick Test (2 minutes)

### Test Edge-TTS Command Line

```bash
# Test basic TTS conversion
edge-tts --text "你好,我是语音助手" --voice zh-CN-XiaoxiaoNeural --write-media /tmp/test.mp3

# Play the generated audio
mpg123 /tmp/test.mp3
# OR using pygame (via Python)
python -c "import pygame; pygame.mixer.init(); pygame.mixer.music.load('/tmp/test.mp3'); pygame.mixer.music.play(); import time; time.sleep(3)"
```

### List Available Chinese Voices

```bash
edge-tts --list-voices | grep "zh-CN"
```

Expected output:
```
Name: zh-CN-XiaoxiaoNeural
Gender: Female

Name: zh-CN-YunxiNeural
Gender: Male

Name: zh-CN-YunyangNeural
Gender: Male
...
```

---

## 4. Module Implementation Checklist (5 minutes overview)

Follow this order when implementing TTS feature:

### Phase 1: Core Infrastructure
- [ ] `src/lib/config.py` - Add TTS config parameters
- [ ] `src/lib/text_preprocessor.py` - Text normalization utilities
- [ ] `src/lib/audio_utils.py` - Audio format conversion utilities

### Phase 2: Hardware Abstraction
- [ ] `src/drivers/audio_player.py` - Audio playback interface (pygame)
- [ ] `tests/unit/test_audio_player.py` - Audio player unit tests

### Phase 3: TTS Engines
- [ ] `src/services/edge_tts_engine.py` - Edge-TTS implementation
- [ ] `src/services/piper_tts_engine.py` - Piper-TTS fallback (optional)
- [ ] `tests/unit/test_tts_engines.py` - Engine unit tests with mocks

### Phase 4: Service Layer
- [ ] `src/services/tts_service.py` - TTS orchestration service
- [ ] `tests/integration/test_tts_flow.py` - End-to-end TTS tests

### Phase 5: Integration
- [ ] `src/services/voice_assistant.py` - Integrate TTS into main loop
- [ ] `tests/integration/test_voice_loop.py` - Full voice interaction test

---

## 5. Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    Voice Assistant (Main)                    │
│  - Listens for wake word ("豆包")                            │
│  - Records user speech                                       │
│  - Transcribes with FunASR                                   │
│  - Gets LLM response from DeepSeek                           │
│  - ✨ NEW: Converts response to speech with TTS              │
│  - ✨ NEW: Plays audio through Bluetooth speaker             │
└─────────────────────────────────────────────────────────────┘
                            │
            ┌───────────────┴───────────────┐
            │                               │
            ▼                               ▼
  ┌─────────────────┐           ┌─────────────────┐
  │  TTS Service    │           │ Audio Player    │
  │  (Orchestrator) │◄─────────►│   (Driver)      │
  └─────────────────┘           └─────────────────┘
            │                               │
            ├───────────┬───────────┐      │
            ▼           ▼           ▼      ▼
     ┌──────────┐ ┌──────────┐ ┌────────────┐
     │ Edge-TTS │ │ Piper-TTS│ │ Bluetooth  │
     │ (Cloud)  │ │ (Local)  │ │  Speaker   │
     └──────────┘ └──────────┘ └────────────┘
```

---

## 6. Development Workflow

### Step-by-Step Implementation

1. **Start with text preprocessing**:
   ```bash
   # Create and test text preprocessor
   touch src/lib/text_preprocessor.py
   touch tests/unit/test_text_preprocessor.py
   pytest tests/unit/test_text_preprocessor.py
   ```

2. **Implement audio player abstraction**:
   ```bash
   touch src/drivers/audio_player.py
   touch tests/unit/test_audio_player.py
   pytest tests/unit/test_audio_player.py
   ```

3. **Build Edge-TTS engine**:
   ```bash
   touch src/services/edge_tts_engine.py
   touch tests/unit/test_tts_engines.py
   pytest tests/unit/test_tts_engines.py -k edge
   ```

4. **Create TTS service orchestrator**:
   ```bash
   touch src/services/tts_service.py
   touch tests/integration/test_tts_flow.py
   pytest tests/integration/test_tts_flow.py
   ```

5. **Integrate into voice assistant**:
   ```bash
   # Modify existing file
   code src/services/voice_assistant.py
   # Add TTS call after LLM response
   pytest tests/integration/test_voice_loop.py
   ```

### Running Tests

```bash
# Run all TTS-related tests
pytest tests/ -v -k tts

# Run with coverage
pytest tests/ --cov=src/services --cov=src/drivers --cov-report=html

# Run specific test file
pytest tests/unit/test_audio_player.py -v
```

---

## 7. Common Issues & Troubleshooting

### Issue: "No module named 'edge_tts'"
**Solution**: 
```bash
pip install edge-tts==6.1.10
```

### Issue: "Bluetooth speaker not playing audio"
**Solution**:
```bash
# Check if Bluetooth device is connected
bluetoothctl info 50:4F:3B:F3:D2:D3

# Reload PulseAudio Bluetooth module
pactl unload-module module-bluetooth-discover
pactl load-module module-bluetooth-discover

# Test audio directly
pactl play-sample /usr/share/sounds/alsa/Front_Center.wav
```

### Issue: "pygame.error: No available audio device"
**Solution**:
```bash
# Ensure SDL audio driver is set
export SDL_AUDIODRIVER=pulseaudio

# Or set in Python code:
import os
os.environ['SDL_AUDIODRIVER'] = 'pulseaudio'
import pygame
```

### Issue: "TTS conversion timeout"
**Solution**:
- Check internet connection (for Edge-TTS)
- Increase `TTS_TIMEOUT` in .env
- Try fallback to Piper-TTS (offline)

### Issue: "Audio choppy or distorted"
**Solution**:
```bash
# Increase pygame buffer size
pygame.mixer.init(frequency=24000, size=-16, channels=2, buffer=2048)
```

---

## 8. Testing Your Implementation

### Manual End-to-End Test

1. Start the voice assistant:
   ```bash
   python src/main.py
   ```

2. Say the wake word: **"豆包"**

3. Ask a question: **"今天天气怎么样?"**

4. Listen for TTS response through Bluetooth speaker

### Expected Behavior:
- ✅ Wake word detected (LED indicator)
- ✅ Speech recorded and transcribed
- ✅ LLM generates response
- ✅ TTS converts text to speech (<3s)
- ✅ Audio plays through Bluetooth speaker
- ✅ Playback can be interrupted by wake word

---

## 9. Performance Benchmarks

| Metric | Target | How to Measure |
|--------|--------|----------------|
| TTS Conversion Time | <3s (100 chars) | `time edge-tts --text "..." --write-media test.mp3` |
| Playback Start Latency | <500ms | Log timestamp between conversion and first audio chunk |
| Interrupt Response | <200ms | Test wake word during playback |
| CPU Usage | <30% | `top -p $(pgrep -f voice_assistant)` |
| Cache Hit Rate | >70% | Check TTS cache logs after 24h operation |

---

## 10. Next Steps

After completing this quickstart:

1. ✅ Review [data-model.md](./data-model.md) for entity definitions
2. ✅ Study [contracts/](./contracts/) for interface specifications
3. ✅ Read [research.md](./research.md) for technical decisions
4. ✅ Follow [plan.md](./plan.md) for implementation phases
5. ✅ Implement modules following the checklist in Section 4

---

## Resources

- **Edge-TTS Documentation**: https://github.com/rany2/edge-tts
- **Pygame Mixer API**: https://www.pygame.org/docs/ref/mixer.html
- **PulseAudio Wiki**: https://www.freedesktop.org/wiki/Software/PulseAudio/
- **Project Constitution**: `.specify/memory/constitution.md`

---

## Support

If you encounter issues not covered in this guide:

1. Check logs in `logs/voice_assistant.log`
2. Review constitution principles in `.specify/memory/constitution.md`
3. Test individual modules with unit tests
4. Verify Bluetooth audio with `pactl` commands

**Happy Coding! 🎙️🔊**
