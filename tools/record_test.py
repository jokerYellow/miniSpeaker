#!/usr/bin/env python3
"""Simple microphone recording test for Raspberry Pi.

Features:
- Lists audio input devices
- Records specified duration from selected device
- Saves to WAV (mono, 16 kHz, 16-bit)
- Prints RMS level stats

Usage:
  python tools/record_test.py --list
  python tools/record_test.py --duration 5 --device 2 --outfile /tmp/test.wav

Run inside the project's virtual environment:
  source .venv/bin/activate
  python tools/record_test.py --duration 5
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import sounddevice as sd
import wave


def list_devices():
    devices = sd.query_devices()
    print("Input/Output audio devices:")
    for i, d in enumerate(devices):
        print(f"[{i}] name='{d['name']}' hostapi={d['hostapi']} max_input_channels={d['max_input_channels']} max_output_channels={d['max_output_channels']}")
    print("\nTip: choose a device index with max_input_channels > 0 for recording.")


def record(duration: float, device: int | None, samplerate: int, channels: int) -> np.ndarray:
    sd.default.samplerate = samplerate
    sd.default.channels = channels
    sd.default.dtype = 'int16'
    if device is not None:
        sd.default.device = device

    print(f"Recording {duration}s at {samplerate} Hz, channels={channels}, device={device}")
    audio = sd.rec(int(duration * samplerate), blocking=True)
    # audio shape: (samples, channels) int16
    return audio.squeeze()  # mono vector if channels == 1


def save_wav(path: Path, audio: np.ndarray, samplerate: int, channels: int):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), 'wb') as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(samplerate)
        # Ensure bytes
        if audio.ndim == 1:
            data = audio.astype(np.int16).tobytes()
        else:
            data = audio.astype(np.int16).tobytes()
        wf.writeframes(data)
    print(f"Saved WAV: {path}")


def rms_stats(audio: np.ndarray):
    a = audio.astype(np.float32)
    frame_ms = 100
    samplerate = 16000
    frame_len = int(samplerate * frame_ms / 1000)
    if frame_len <= 0:
        frame_len = 1
    rms_vals = []
    for start in range(0, len(a), frame_len):
        chunk = a[start:start + frame_len]
        if len(chunk) == 0:
            break
        rms = float(np.sqrt(np.mean(chunk**2))) if len(chunk) else 0.0
        rms_vals.append(rms)
    arr = np.array(rms_vals, dtype=np.float32)
    if arr.size == 0:
        return {
            'min': 0.0,
            'max': 0.0,
            'mean': 0.0,
            'median': 0.0
        }
    return {
        'min': float(arr.min()),
        'max': float(arr.max()),
        'mean': float(arr.mean()),
        'median': float(np.median(arr)),
    }


def main():
    parser = argparse.ArgumentParser(description="Raspberry Pi microphone record test")
    parser.add_argument('--list', action='store_true', help='List audio devices and exit')
    parser.add_argument('--duration', type=float, default=5.0, help='Record duration in seconds')
    parser.add_argument('--device', type=int, default=None, help='Audio device index (see --list)')
    parser.add_argument('--samplerate', type=int, default=16000, help='Sample rate in Hz')
    parser.add_argument('--channels', type=int, default=1, help='Number of channels (1=mono)')
    parser.add_argument('--outfile', type=str, default='logs/test_record.wav', help='Output WAV path')
    args = parser.parse_args()

    if args.list:
        list_devices()
        sys.exit(0)

    try:
        audio = record(args.duration, args.device, args.samplerate, args.channels)
    except Exception as e:
        print(f"❌ Recording failed: {e}")
        print("Hints:\n - Ensure microphone is connected and not busy\n - If using SSH, verify PULSE/DBUS/XDG env vars (see start_ssh.sh)\n - Try selecting a specific input device via --device and check --list")
        sys.exit(1)

    stats = rms_stats(audio)
    print(f"RMS stats (100ms frames): min={stats['min']:.1f} max={stats['max']:.1f} mean={stats['mean']:.1f} median={stats['median']:.1f}")

    try:
        save_wav(Path(args.outfile), audio, args.samplerate, args.channels)
    except Exception as e:
        print(f"❌ Save failed: {e}")
        sys.exit(1)

    print("✅ Recording test completed")


if __name__ == '__main__':
    main()
