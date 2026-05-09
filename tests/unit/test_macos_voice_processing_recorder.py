from __future__ import annotations

from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from src.drivers.macos_voice_processing_recorder import MacOSVoiceProcessingRecorder


class FakeStdout:
    def __init__(self, payload: bytes):
        self.payload = bytearray(payload)

    def read(self, size: int) -> bytes:
        if not self.payload:
            return b""
        chunk = bytes(self.payload[:size])
        del self.payload[:size]
        return chunk


class FakeProcess:
    def __init__(self, payload: bytes):
        self.stdout = FakeStdout(payload)
        self.terminated = False
        self.waited = False

    def poll(self):
        return None

    def terminate(self):
        self.terminated = True

    def wait(self, timeout=None):
        del timeout
        self.waited = True


def test_macos_voice_processing_recorder_streams_fixed_size_chunks():
    audio = np.arange(3200, dtype=np.int16)
    process = FakeProcess(audio.tobytes())
    recorder = MacOSVoiceProcessingRecorder(
        sample_rate=16000,
        channels=1,
        process_factory=lambda *_args, **_kwargs: process,
        helper_builder=lambda: "/tmp/fake-helper",
    )

    chunks = recorder.stream_chunks(chunk_duration=0.1)

    first = next(chunks)
    second = next(chunks)

    assert first.shape == (1600,)
    assert second.shape == (1600,)
    assert first[0] == 0
    assert second[0] == 1600


def test_macos_voice_processing_recorder_close_terminates_helper():
    process = FakeProcess(np.zeros(160, dtype=np.int16).tobytes())
    recorder = MacOSVoiceProcessingRecorder(
        sample_rate=16000,
        channels=1,
        process_factory=lambda *_args, **_kwargs: process,
        helper_builder=lambda: "/tmp/fake-helper",
    )
    next(recorder.stream_chunks(chunk_duration=0.01))

    recorder.close()

    assert process.terminated is True
    assert process.waited is True
