from __future__ import annotations

import json
from pathlib import Path
import sys
import wave

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from src.services.aec_debug_collector import AECDebugCollector


def test_collector_persists_audio_and_metadata(tmp_path):
    collector = AECDebugCollector(base_dir=tmp_path, max_windows=5)

    raw = np.full(1600, 1200, dtype=np.int16)
    processed = np.full(800, 400, dtype=np.int16)
    reference = np.full(1600, 900, dtype=np.int16)
    collector.record_window(
        raw_chunk=raw,
        processed_chunk=processed,
        reference_chunk=reference,
        sample_rate=16000,
        diagnostics={
            "window_index": 7,
            "reference_active": True,
            "reference_age_ms": 25.2,
            "reference_rms": 900.0,
            "reference_peak": 900,
            "frames": 80,
            "voice_frames": 31,
            "min_voice_frames": 30,
            "raw_rms": 1200.0,
            "raw_peak": 1200,
            "processed_rms": 400.0,
            "processed_peak": 400,
        },
    )

    windows = collector.list_windows()
    assert len(windows) == 1
    item = windows[0]
    assert item["window_index"] == 7
    assert item["duration_ms"] == 100
    assert item["raw_samples"] == 1600
    assert item["processed_samples"] == 800
    assert item["reference_samples"] == 1600
    assert item["reference_rms"] == 900.0
    assert item["reference_peak"] == 900
    assert item["aec_delta_rms"] == 800.0
    assert round(item["aec_ratio_rms"], 4) == round(400.0 / 1200.0, 4)
    assert item["local_vad_detected"] is True
    assert (tmp_path / item["raw_file"]).exists()
    assert (tmp_path / item["processed_file"]).exists()
    assert (tmp_path / item["reference_file"]).exists()
    assert collector.get_recording() is None
    recording = collector.finalize_recording()
    assert recording["window_count"] == 1
    assert recording["raw_file"] == "session_raw.wav"
    assert recording["processed_file"] == "session_processed.wav"
    assert recording["reference_file"] == "session_reference.wav"
    assert (tmp_path / recording["raw_file"]).exists()
    assert (tmp_path / recording["processed_file"]).exists()
    assert (tmp_path / recording["reference_file"]).exists()

    index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert index["recording"]["window_count"] == 1
    assert index["windows"][0]["window_index"] == 7


def test_collector_finalizes_session_audio_on_raw_timeline(tmp_path):
    collector = AECDebugCollector(base_dir=tmp_path, max_windows=5)
    collector.record_window(
        raw_chunk=np.full(1600, 100, dtype=np.int16),
        processed_chunk=np.full(800, 50, dtype=np.int16),
        reference_chunk=np.full(400, 75, dtype=np.int16),
        sample_rate=16000,
        diagnostics={
            "window_index": 1,
            "reference_active": True,
            "reference_age_ms": 10.0,
            "frames": 10,
            "voice_frames": 5,
            "min_voice_frames": 3,
            "raw_rms": 100.0,
            "raw_peak": 100,
            "processed_rms": 50.0,
            "processed_peak": 50,
            "reference_rms": 75.0,
            "reference_peak": 75,
        },
    )

    recording = collector.finalize_recording()

    frame_counts = {}
    for key in ("raw_file", "processed_file", "reference_file"):
        with wave.open(str(tmp_path / recording[key]), "rb") as wav:
            frame_counts[key] = wav.getnframes()
    assert frame_counts == {
        "raw_file": 1600,
        "processed_file": 1600,
        "reference_file": 1600,
    }


def test_collector_rolls_old_windows(tmp_path):
    collector = AECDebugCollector(base_dir=tmp_path, max_windows=2)

    for idx in range(1, 4):
        audio = np.full(160, idx, dtype=np.int16)
        collector.record_window(
            raw_chunk=audio,
            processed_chunk=audio,
            reference_chunk=audio,
            sample_rate=16000,
            diagnostics={
                "window_index": idx,
                "reference_active": False,
                "reference_age_ms": -1.0,
                "frames": 1,
                "voice_frames": 0,
                "min_voice_frames": 1,
                "raw_rms": float(idx),
                "raw_peak": idx,
                "processed_rms": float(idx),
                "processed_peak": idx,
            },
        )

    windows = collector.list_windows()
    assert [item["window_index"] for item in windows] == [3, 2]
    assert not (tmp_path / "raw_000001.wav").exists()
    assert not (tmp_path / "processed_000001.wav").exists()
    assert not (tmp_path / "reference_000001.wav").exists()
    assert collector.get_recording() is None
    recording = collector.finalize_recording()
    assert recording["window_count"] == 3


def test_collector_handles_zero_raw_rms_ratio(tmp_path):
    collector = AECDebugCollector(base_dir=tmp_path, max_windows=2)
    collector.record_window(
        raw_chunk=np.zeros(160, dtype=np.int16),
        processed_chunk=np.zeros(0, dtype=np.int16),
        reference_chunk=np.zeros(160, dtype=np.int16),
        sample_rate=16000,
        diagnostics={
            "window_index": 1,
            "reference_active": True,
            "reference_age_ms": 10.0,
            "frames": 1,
            "voice_frames": 0,
            "min_voice_frames": 1,
            "raw_rms": 0.0,
            "raw_peak": 0,
            "processed_rms": 0.0,
            "processed_peak": 0,
        },
    )

    assert collector.list_windows()[0]["aec_ratio_rms"] is None
    assert collector.get_recording() is None
    recording = collector.finalize_recording()
    assert recording["aec_ratio_rms"] is None


def test_collector_reset_clears_session_audio(tmp_path):
    collector = AECDebugCollector(base_dir=tmp_path, max_windows=2)
    collector.record_window(
        raw_chunk=np.full(160, 100, dtype=np.int16),
        processed_chunk=np.full(160, 50, dtype=np.int16),
        reference_chunk=np.full(160, 75, dtype=np.int16),
        sample_rate=16000,
        diagnostics={
            "window_index": 1,
            "reference_active": True,
            "reference_age_ms": 10.0,
            "frames": 1,
            "voice_frames": 1,
            "min_voice_frames": 1,
            "raw_rms": 100.0,
            "raw_peak": 100,
            "processed_rms": 50.0,
            "processed_peak": 50,
        },
    )

    collector.reset()

    assert collector.get_recording() is None
    assert collector.list_windows() == []
    assert not (tmp_path / "session_raw.wav").exists()
