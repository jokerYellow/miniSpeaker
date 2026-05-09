from __future__ import annotations

import json
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from src.services.aec_debug_collector import AECDebugCollector
from src.services.aec_debug_server import AECDebugServer


class FakeController:
    def __init__(self):
        self.state = {"state": "running", "active": True, "last_error": None}
        self.start_calls = 0
        self.stop_calls = 0

    def get_status(self):
        return dict(self.state)

    def start_session(self):
        self.start_calls += 1
        self.state = {"state": "running", "active": True, "last_error": None}

    def stop_session(self):
        self.stop_calls += 1
        self.state = {"state": "idle", "active": False, "last_error": None}


def test_server_serves_windows_and_audio(tmp_path):
    collector = AECDebugCollector(base_dir=tmp_path, max_windows=5)
    controller = FakeController()
    collector.record_window(
        raw_chunk=np.full(160, 100, dtype=np.int16),
        processed_chunk=np.full(160, 50, dtype=np.int16),
        sample_rate=16000,
        diagnostics={
            "window_index": 1,
            "reference_active": True,
            "reference_age_ms": 12.5,
            "frames": 1,
            "voice_frames": 1,
            "min_voice_frames": 1,
            "raw_rms": 100.0,
            "raw_peak": 100,
            "processed_rms": 50.0,
            "processed_peak": 50,
        },
    )
    collector.finalize_recording()

    server = AECDebugServer(collector=collector, controller=controller, host="127.0.0.1", port=0)
    server.start()
    try:
        base = f"http://127.0.0.1:{server.port}"
        with urlopen(f"{base}/api/windows") as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["recording"]["window_count"] == 1
        assert payload["session"]["state"] == "running"

        audio_name = payload["recording"]["raw_file"]
        with urlopen(f"{base}/audio/{audio_name}") as response:
            assert response.status == 200
            assert response.headers["Content-Type"] == "audio/wav"
            assert response.headers["Cache-Control"] == "no-store"
            assert response.read().startswith(b"RIFF")

        with urlopen(f"{base}/") as response:
            html = response.read().decode("utf-8")
            assert response.headers["Cache-Control"] == "no-store"
        assert "AEC Debug Monitor" in html
        assert "开启实时对话" in html
        assert "?ts=" in html
        assert "setInterval(refresh, 1000)" not in html
        assert "waitForIdleAfterStop" in html

        with urlopen(Request(f"{base}/api/session/stop", method="POST")) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["session"]["state"] == "idle"
        assert controller.stop_calls == 1

        with urlopen(Request(f"{base}/api/session/start", method="POST")) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["session"]["state"] == "running"
        assert controller.start_calls == 1
    finally:
        server.stop()


def test_server_returns_404_for_missing_audio(tmp_path):
    collector = AECDebugCollector(base_dir=tmp_path, max_windows=5)
    server = AECDebugServer(collector=collector, host="127.0.0.1", port=0)
    server.start()
    try:
        base = f"http://127.0.0.1:{server.port}"
        try:
            urlopen(f"{base}/audio/missing.wav")
        except HTTPError as exc:
            assert exc.code == 404
        else:
            raise AssertionError("expected missing audio to return 404")
    finally:
        server.stop()
