"""macOS system voice-processing recorder using AVAudioEngine."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import threading
from typing import Callable, Optional

import numpy as np

from lib.exceptions import AudioDeviceError
from lib.logger import get_logger

logger = get_logger(__name__)


class MacOSVoiceProcessingRecorder:
    """Capture macOS voice-processed microphone PCM via a small Swift helper."""

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        device_index: Optional[int] = None,
        *,
        process_factory: Callable = subprocess.Popen,
        helper_builder: Optional[Callable[[], str]] = None,
    ):
        if not sys.platform == "darwin":
            raise AudioDeviceError("macOS voice processing recorder requires Darwin")
        if channels != 1:
            raise AudioDeviceError("macOS voice processing recorder supports mono input only")
        if sample_rate <= 0:
            raise AudioDeviceError("sample_rate must be > 0")
        if device_index is not None:
            logger.warning("macOS voice processing recorder ignores AUDIO_DEVICE_INDEX")

        self.sample_rate = sample_rate
        self.channels = channels
        self.device_index = device_index
        self._process_factory = process_factory
        self._helper_builder = helper_builder or self._build_helper
        self._process = None
        self._stderr_thread: threading.Thread | None = None

    def stream_chunks(self, chunk_duration: float = 0.8):
        if chunk_duration <= 0:
            raise ValueError("chunk_duration must be positive")
        chunk_samples = int(chunk_duration * self.sample_rate)
        if chunk_samples <= 0:
            raise ValueError("chunk_duration too small for current sample rate")

        self._ensure_process()
        bytes_per_chunk = chunk_samples * 2
        logger.info(
            "Starting macOS voice-processing audio stream (chunk_duration=%.2fs, samples=%s)",
            chunk_duration,
            chunk_samples,
        )

        while True:
            data = self._read_exact(bytes_per_chunk)
            if not data:
                raise AudioDeviceError("macOS voice-processing helper stopped producing audio")
            chunk = np.frombuffer(data, dtype=np.int16).copy()
            rms, peak = self._audio_level_stats(chunk)
            logger.info(
                "macOS voice-processing chunk: samples=%s rms=%.1f peak=%s",
                len(chunk),
                rms,
                peak,
            )
            yield chunk

    def close(self) -> None:
        process = self._process
        self._process = None
        if process is None:
            return
        try:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2)

    def _ensure_process(self) -> None:
        if self._process is not None and self._process.poll() is None:
            return
        helper_path = self._helper_builder()
        try:
            self._process = self._process_factory(
                [helper_path, str(self.sample_rate)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL,
                bufsize=0,
            )
        except Exception as exc:
            raise AudioDeviceError(f"Failed to start macOS voice-processing helper: {exc}") from exc
        self._start_stderr_drain()

    def _read_exact(self, size: int) -> bytes:
        if self._process is None or self._process.stdout is None:
            return b""
        chunks = bytearray()
        while len(chunks) < size:
            part = self._process.stdout.read(size - len(chunks))
            if not part:
                return b""
            chunks.extend(part)
        return bytes(chunks)

    def _audio_level_stats(self, audio: np.ndarray) -> tuple[float, int]:
        if audio.size == 0:
            return 0.0, 0
        flattened = np.asarray(audio, dtype=np.int16).flatten()
        rms = float(np.sqrt(np.mean(flattened.astype(np.float32) ** 2)))
        peak = int(np.max(np.abs(flattened.astype(np.int32))))
        return round(rms, 1), peak

    def _start_stderr_drain(self) -> None:
        process = self._process
        stderr = getattr(process, "stderr", None)
        if process is None or stderr is None:
            return

        def drain() -> None:
            for line in iter(stderr.readline, b""):
                text = line.decode("utf-8", errors="replace").strip()
                if text:
                    logger.info("macOS voice-processing helper: %s", text)

        self._stderr_thread = threading.Thread(
            target=drain,
            name="MacOSVoiceProcessingRecorder-stderr",
            daemon=True,
        )
        self._stderr_thread.start()

    def _build_helper(self) -> str:
        source_path = Path(__file__).with_name("macos_voice_processing_capture.swift")
        binary_dir = Path(__file__).resolve().parents[2] / ".cache"
        binary_dir.mkdir(parents=True, exist_ok=True)
        binary_path = binary_dir / "macos_voice_processing_capture"
        if (
            binary_path.exists()
            and binary_path.stat().st_mtime >= source_path.stat().st_mtime
        ):
            return str(binary_path)
        try:
            subprocess.run(
                ["swiftc", str(source_path), "-o", str(binary_path)],
                check=True,
                capture_output=True,
                text=True,
            )
        except FileNotFoundError as exc:
            raise AudioDeviceError("swiftc is required for macOS voice processing capture") from exc
        except subprocess.CalledProcessError as exc:
            raise AudioDeviceError(
                f"Failed to build macOS voice-processing helper: {exc.stderr}"
            ) from exc
        return str(binary_path)
