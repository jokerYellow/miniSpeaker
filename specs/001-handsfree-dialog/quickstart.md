# Quickstart: Hands-Free Conversation Mode

## 1. Prerequisites
- Raspberry Pi 4B (or x86 dev box) running Python 3.9+
- USB microphone detected by `sounddevice`
- Existing voice assistant configured and working in wake-word mode

## 2. Update Configuration
1. Copy `.env.example` to `.env` if not already done.
2. Add the following keys (names subject to final implementation):
   ```env
   HANDSFREE_ENABLED=false        # default launch behavior
   HANDSFREE_SILENCE_SECONDS=1.5  # stop condition
   HANDSFREE_MIN_SPEECH=0.5
   HANDSFREE_CONTROL_PHRASES="开启对话,关闭对话"
   ```
3. Ensure recording paths/log directories exist (`logs/`, `audio/`).

## 3. Install Dependencies
```bash
pip install -r requirements.txt
```

## 4. Run the Assistant in Hands-Free Mode
- One-shot CLI flag:
  ```bash
  python src/main.py --handsfree
  ```
- Or toggle at runtime by saying “开启对话” (enter) / “关闭对话” (pause) once the assistant is running.

## 5. Verify Behavior
1. On startup you should see `模式：免唤醒监听`.
2. Speak a short sentence (“今天周末安排什么好玩？”). Expect prompt detection message followed by transcription + LLM response.
3. Play background noise (music at moderate volume). System should stay idle.
4. Say “关闭对话” to confirm it stops listening; say “开启对话” to resume.

## 6. Troubleshooting
- **No trigger**: Re-run `python src/main.py --handsfree --recalibrate-noise` (if provided) to rebuild the noise profile.
- **Frequent false triggers**: Increase `HANDSFREE_MIN_SPEECH` to 0.7 and `HANDSFREE_SILENCE_SECONDS` to 2.0.
- **Control phrase ignored**: Check logs for `command=开启对话` entries; if absent, verify ASR language is set to Chinese.
