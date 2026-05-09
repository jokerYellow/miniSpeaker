"""Persist AEC debug windows for local monitoring."""

from __future__ import annotations

import base64
from collections import deque
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import queue
import threading
from typing import Any

import numpy as np

from lib.audio_utils import save_audio_to_wav


@dataclass(frozen=True)
class _WindowFiles:
    raw_file: Path
    processed_file: Path
    reference_file: Path


class AECDebugCollector:
    """Thread-safe rolling store of AEC debug windows."""

    INDEX_FILENAME = "index.json"
    RAW_SESSION_FILENAME = "session_raw.wav"
    PROCESSED_SESSION_FILENAME = "session_processed.wav"
    REFERENCE_SESSION_FILENAME = "session_reference.wav"

    def __init__(self, base_dir: str | Path, max_windows: int = 200):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.max_windows = max(1, int(max_windows))
        self._lock = threading.RLock()
        self._windows: deque[dict[str, Any]] = deque()
        self._files: dict[int, _WindowFiles] = {}
        self._recording: dict[str, Any] | None = None
        self._recording_started_at: str | None = None
        self._recording_updated_at: str | None = None
        self._total_windows = 0
        self._raw_buffer = bytearray()
        self._processed_buffer = bytearray()
        self._reference_buffer = bytearray()
        self._raw_square_sum = 0.0
        self._processed_square_sum = 0.0
        self._reference_square_sum = 0.0
        self._raw_peak = 0
        self._processed_peak = 0
        self._reference_peak = 0
        self._live_subscribers: list[queue.Queue] = []
        self._subscribers_lock = threading.Lock()
        self._live_frame_counter = 0
        self._load_existing_index()

    def record_window(
        self,
        *,
        raw_chunk: np.ndarray,
        processed_chunk: np.ndarray,
        reference_chunk: np.ndarray | None = None,
        sample_rate: int,
        diagnostics: dict[str, Any],
    ) -> dict[str, Any]:
        window_index = int(diagnostics["window_index"])
        raw_file = self.base_dir / f"raw_{window_index:06d}.wav"
        processed_file = self.base_dir / f"processed_{window_index:06d}.wav"
        reference_file = self.base_dir / f"reference_{window_index:06d}.wav"
        if reference_chunk is None:
            reference_chunk = np.array([], dtype=np.int16)
        save_audio_to_wav(raw_chunk, str(raw_file), sample_rate=sample_rate)
        save_audio_to_wav(processed_chunk, str(processed_file), sample_rate=sample_rate)
        save_audio_to_wav(reference_chunk, str(reference_file), sample_rate=sample_rate)

        captured_at = datetime.now().isoformat(timespec="seconds")
        raw_rms = float(diagnostics.get("raw_rms", 0.0))
        processed_rms = float(diagnostics.get("processed_rms", 0.0))
        metadata = {
            **diagnostics,
            "captured_at": captured_at,
            "sample_rate": int(sample_rate),
            "duration_ms": int(round(len(raw_chunk) / sample_rate * 1000)) if sample_rate else 0,
            "raw_samples": int(len(raw_chunk)),
            "processed_samples": int(len(processed_chunk)),
            "reference_samples": int(len(reference_chunk)),
            "aec_delta_rms": round(raw_rms - processed_rms, 1),
            "aec_ratio_rms": None if raw_rms == 0 else round(processed_rms / raw_rms, 4),
            "local_vad_detected": bool(len(processed_chunk) > 0),
            "raw_file": raw_file.name,
            "processed_file": processed_file.name,
            "reference_file": reference_file.name,
        }

        with self._lock:
            if self._recording_started_at is None:
                self._recording_started_at = captured_at
            self._recording_updated_at = captured_at
            self._total_windows += 1
            self._windows.appendleft(metadata)
            self._files[window_index] = _WindowFiles(
                raw_file=raw_file,
                processed_file=processed_file,
                reference_file=reference_file,
            )
            self._accumulate_recording_locked(raw_chunk, processed_chunk, reference_chunk)
            self._trim_locked()
            self._write_index_locked()
            result = dict(metadata)
        event_data = {
            "type": "window",
            "window_index": window_index,
            "timestamp": metadata["captured_at"],
            "sample_rate": int(sample_rate),
            "raw_pcm_b64": base64.b64encode(
                np.asarray(raw_chunk, dtype=np.int16).tobytes()
            ).decode("ascii"),
            "processed_pcm_b64": base64.b64encode(
                np.asarray(processed_chunk, dtype=np.int16).tobytes()
            ).decode("ascii"),
            "vad": {
                "reference_active": bool(diagnostics.get("reference_active", False)),
                "voice_frames": int(diagnostics.get("voice_frames", 0)),
                "frames": int(diagnostics.get("frames", 0)),
                "raw_rms": float(diagnostics.get("raw_rms", 0.0)),
                "processed_rms": float(diagnostics.get("processed_rms", 0.0)),
                "aec_warmup_active": bool(diagnostics.get("aec_warmup_active", False)),
                "emitted_samples": int(diagnostics.get("emitted_samples", 0)),
            },
        }
        self._notify_live_subscribers(event_data)
        return result

    def list_windows(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(item) for item in self._windows]

    def get_recording(self) -> dict[str, Any] | None:
        with self._lock:
            return dict(self._recording) if self._recording is not None else None

    def finalize_recording(self, *, sample_rate: int | None = None) -> dict[str, Any] | None:
        with self._lock:
            if not self._windows:
                self._recording = None
                self._write_index_locked()
                return None
            latest = self._windows[0]
            sample_rate = int(sample_rate or latest["sample_rate"])
            raw_samples = len(self._raw_buffer) // 2
            processed_samples = len(self._processed_buffer) // 2
            reference_samples = len(self._reference_buffer) // 2
            raw_rms = round((self._raw_square_sum / raw_samples) ** 0.5, 1) if raw_samples else 0.0
            processed_rms = (
                round((self._processed_square_sum / processed_samples) ** 0.5, 1)
                if processed_samples
                else 0.0
            )
            reference_rms = (
                round((self._reference_square_sum / reference_samples) ** 0.5, 1)
                if reference_samples
                else 0.0
            )
            save_audio_to_wav(
                np.frombuffer(self._raw_buffer, dtype=np.int16).copy(),
                str(self.base_dir / self.RAW_SESSION_FILENAME),
                sample_rate=sample_rate,
            )
            save_audio_to_wav(
                np.frombuffer(self._processed_buffer, dtype=np.int16).copy(),
                str(self.base_dir / self.PROCESSED_SESSION_FILENAME),
                sample_rate=sample_rate,
            )
            save_audio_to_wav(
                np.frombuffer(self._reference_buffer, dtype=np.int16).copy(),
                str(self.base_dir / self.REFERENCE_SESSION_FILENAME),
                sample_rate=sample_rate,
            )
            self._recording = {
                "captured_at_start": self._recording_started_at or latest["captured_at"],
                "updated_at": self._recording_updated_at or latest["captured_at"],
                "sample_rate": sample_rate,
                "window_count": self._total_windows,
                "duration_ms": int(round(raw_samples / sample_rate * 1000)) if sample_rate else 0,
                "raw_samples": raw_samples,
                "processed_samples": processed_samples,
                "reference_samples": reference_samples,
                "raw_rms": raw_rms,
                "processed_rms": processed_rms,
                "reference_rms": reference_rms,
                "raw_peak": self._raw_peak,
                "processed_peak": self._processed_peak,
                "reference_peak": self._reference_peak,
                "aec_delta_rms": round(raw_rms - processed_rms, 1),
                "aec_ratio_rms": None if raw_rms == 0 else round(processed_rms / raw_rms, 4),
                "local_vad_detected": any(item["local_vad_detected"] for item in self._windows),
                "reference_active": bool(latest.get("reference_active", False)),
                "reference_age_ms": latest.get("reference_age_ms", -1.0),
                "voice_frames": latest.get("voice_frames", 0),
                "frames": latest.get("frames", 0),
                "min_voice_frames": latest.get("min_voice_frames", 0),
                "raw_file": self.RAW_SESSION_FILENAME,
                "processed_file": self.PROCESSED_SESSION_FILENAME,
                "reference_file": self.REFERENCE_SESSION_FILENAME,
            }
            self._write_index_locked()
            return dict(self._recording)

    def reset(self) -> None:
        with self._lock:
            for path in self.base_dir.glob("*"):
                if path.is_file():
                    path.unlink()
            self._windows.clear()
            self._files.clear()
            self._recording = None
            self._recording_started_at = None
            self._recording_updated_at = None
            self._total_windows = 0
            self._raw_buffer = bytearray()
            self._processed_buffer = bytearray()
            self._reference_buffer = bytearray()
            self._raw_square_sum = 0.0
            self._processed_square_sum = 0.0
            self._reference_square_sum = 0.0
            self._raw_peak = 0
            self._processed_peak = 0
            self._reference_peak = 0

    def get_audio_path(self, filename: str) -> Path | None:
        path = (self.base_dir / filename).resolve()
        try:
            path.relative_to(self.base_dir.resolve())
        except ValueError:
            return None
        return path if path.exists() else None

    def add_live_subscriber(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=10)
        with self._subscribers_lock:
            self._live_subscribers.append(q)
        return q

    def remove_live_subscriber(self, q: queue.Queue) -> None:
        with self._subscribers_lock:
            try:
                self._live_subscribers.remove(q)
            except ValueError:
                pass

    def close_all_live_subscribers(self) -> None:
        with self._subscribers_lock:
            for q in self._live_subscribers:
                try:
                    q.put_nowait(None)
                except queue.Full:
                    pass
            self._live_subscribers.clear()

    def push_live_frame(
        self,
        chunk: np.ndarray,
        *,
        sample_rate: int,
        vad: dict[str, Any] | None = None,
    ) -> None:
        """Push a raw audio chunk directly to live subscribers without writing files."""
        with self._subscribers_lock:
            if not self._live_subscribers:
                return
        self._live_frame_counter += 1
        rms = float(np.sqrt(np.mean(np.asarray(chunk, dtype=np.float32) ** 2))) if chunk.size else 0.0
        event_data = {
            "type": "window",
            "window_index": self._live_frame_counter,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "sample_rate": int(sample_rate),
            "raw_pcm_b64": base64.b64encode(
                np.asarray(chunk, dtype=np.int16).tobytes()
            ).decode("ascii"),
            "processed_pcm_b64": "",
            "vad": vad or {
                "reference_active": False,
                "voice_frames": 0,
                "frames": 0,
                "raw_rms": rms,
                "processed_rms": rms,
                "aec_warmup_active": False,
                "emitted_samples": int(chunk.size),
            },
        }
        self._notify_live_subscribers(event_data)

    def push_transcript_event(self, event_type: str, text: str) -> None:
        """Push a transcript event (partial/user/assistant) to live subscribers."""
        with self._subscribers_lock:
            if not self._live_subscribers:
                return
        self._notify_live_subscribers({
            "type": "transcript",
            "event_type": event_type,
            "text": text,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        })

    def _notify_live_subscribers(self, event_data: dict) -> None:
        dead: list[queue.Queue] = []
        with self._subscribers_lock:
            for q in self._live_subscribers:
                try:
                    q.put_nowait(event_data)
                except queue.Full:
                    dead.append(q)
            for q in dead:
                try:
                    self._live_subscribers.remove(q)
                except ValueError:
                    pass

    def _trim_locked(self) -> None:
        while len(self._windows) > self.max_windows:
            removed = self._windows.pop()
            index = int(removed["window_index"])
            files = self._files.pop(index, None)
            if files is None:
                continue
            for path in (files.raw_file, files.processed_file, files.reference_file):
                if path.exists():
                    path.unlink()

    def _write_index_locked(self) -> None:
        payload = {"recording": self._recording, "windows": list(self._windows)}
        index_path = self.base_dir / self.INDEX_FILENAME
        temp_path = self.base_dir / f"{self.INDEX_FILENAME}.tmp"
        temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temp_path.replace(index_path)

    def _load_existing_index(self) -> None:
        index_path = self.base_dir / self.INDEX_FILENAME
        if not index_path.exists():
            return
        try:
            payload = json.loads(index_path.read_text(encoding="utf-8"))
        except Exception:
            return
        recording = payload.get("recording")
        if isinstance(recording, dict):
            self._recording = dict(recording)
            self._recording_started_at = recording.get("captured_at_start")
            self._recording_updated_at = recording.get("updated_at")
            self._total_windows = int(recording.get("window_count", 0))
        windows = payload.get("windows", [])
        for item in windows[: self.max_windows]:
            self._windows.append(dict(item))
            index = int(item["window_index"])
            self._files[index] = _WindowFiles(
                raw_file=self.base_dir / item["raw_file"],
                processed_file=self.base_dir / item["processed_file"],
                reference_file=self.base_dir / item.get("reference_file", ""),
            )
        if self._total_windows == 0:
            self._total_windows = len(self._windows)

    def _accumulate_recording_locked(
        self,
        raw_chunk: np.ndarray,
        processed_chunk: np.ndarray,
        reference_chunk: np.ndarray,
    ) -> None:
        raw_audio = np.asarray(raw_chunk, dtype=np.int16).flatten()
        processed_audio = self._fit_to_length(processed_chunk, len(raw_audio))
        reference_audio = self._fit_to_length(reference_chunk, len(raw_audio))
        self._raw_buffer.extend(raw_audio.tobytes())
        self._processed_buffer.extend(processed_audio.tobytes())
        self._reference_buffer.extend(reference_audio.tobytes())
        self._raw_square_sum += float(np.sum(raw_audio.astype(np.float32) ** 2))
        self._processed_square_sum += float(np.sum(processed_audio.astype(np.float32) ** 2))
        self._reference_square_sum += float(np.sum(reference_audio.astype(np.float32) ** 2))
        if raw_audio.size:
            self._raw_peak = max(self._raw_peak, int(np.max(np.abs(raw_audio.astype(np.int32)))))
        if processed_audio.size:
            self._processed_peak = max(
                self._processed_peak,
                int(np.max(np.abs(processed_audio.astype(np.int32)))),
            )
        if reference_audio.size:
            self._reference_peak = max(
                self._reference_peak,
                int(np.max(np.abs(reference_audio.astype(np.int32)))),
            )

    def _fit_to_length(self, audio: np.ndarray, target_length: int) -> np.ndarray:
        fitted = np.asarray(audio, dtype=np.int16).flatten()
        if target_length <= 0:
            return np.array([], dtype=np.int16)
        if len(fitted) == target_length:
            return fitted
        if len(fitted) > target_length:
            return fitted[:target_length].copy()
        return np.pad(fitted, (0, target_length - len(fitted))).astype(np.int16)
