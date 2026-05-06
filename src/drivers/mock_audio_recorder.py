"""Mock audio recorder for testing without hardware.

Provides fake audio data for development and testing.
"""

import uuid
import time
from typing import Optional
from datetime import datetime
import numpy as np

from lib.data_models import AudioRecording
from lib.logger import get_logger

logger = get_logger(__name__)


class MockAudioRecorder:
    """Mock audio recorder that generates fake audio data."""

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        device_index: Optional[int] = None,
    ):
        """Initialize mock audio recorder.

        Args:
            sample_rate: Sample rate in Hz
            channels: Number of audio channels
            device_index: Ignored (for interface compatibility)
        """
        self.sample_rate = sample_rate
        self.channels = channels
        self.device_index = device_index
        self._recording = False
        logger.info("Mock audio recorder initialized")

    def start_recording(self) -> None:
        """Start mock recording."""
        if self._recording:
            raise RuntimeError("Already recording")
        self._recording = True
        logger.info("Mock recording started")

    def stop_recording(self) -> np.ndarray:
        """Stop mock recording and return fake audio.

        Returns:
            Fake audio data as NumPy array
        """
        if not self._recording:
            raise RuntimeError("Not currently recording")

        self._recording = False
        # Generate 3 seconds of fake audio (sine wave)
        duration = 3.0
        samples = int(duration * self.sample_rate)
        t = np.linspace(0, duration, samples, False)
        audio_data = (np.sin(2 * np.pi * 440 * t) * 32767 * 0.5).astype(np.int16)
        logger.info(f"Mock recording stopped: {len(audio_data)} samples")
        return audio_data

    def record(self, duration: float) -> np.ndarray:
        """Record mock audio for specified duration.

        Args:
            duration: Recording duration in seconds

        Returns:
            Fake audio data as NumPy array
        """
        if duration <= 0:
            raise ValueError(f"duration must be > 0, got {duration}")

        logger.info(f"Mock recording for {duration} seconds...")
        time.sleep(duration * 0.1)  # Simulate recording time

        # Generate sine wave
        samples = int(duration * self.sample_rate)
        t = np.linspace(0, duration, samples, False)
        audio_data = (np.sin(2 * np.pi * 440 * t) * 32767 * 0.5).astype(np.int16)
        logger.info(f"Mock recording complete: {len(audio_data)} samples")
        return audio_data

    def record_with_callback(
        self, duration: float, callback=None
    ) -> AudioRecording:
        """Record mock audio and create AudioRecording object.

        Args:
            duration: Recording duration in seconds
            callback: Ignored (for interface compatibility)

        Returns:
            AudioRecording object with fake data
        """
        start_time = datetime.now()
        audio_data = self.record(duration)

        recording = AudioRecording(
            id=str(uuid.uuid4()),
            audio_data=audio_data,
            duration=duration,
            sample_rate=self.sample_rate,
            channels=self.channels,
            format="int16",
            file_path=None,
            timestamp=start_time,
        )

        return recording

    def stream_chunks(self, chunk_duration: float = 0.8):
        """Yield deterministic fake audio chunks for realtime tests."""
        if chunk_duration <= 0:
            raise ValueError("chunk_duration must be positive")

        samples = int(chunk_duration * self.sample_rate)
        t = np.linspace(0, chunk_duration, samples, False)
        chunk = (np.sin(2 * np.pi * 440 * t) * 32767 * 0.5).astype(np.int16)
        while True:
            time.sleep(chunk_duration * 0.05)
            yield chunk.copy()

    def is_recording(self) -> bool:
        """Check if currently recording."""
        return self._recording

    def close(self) -> None:
        """Close mock recorder."""
        if self._recording:
            self.stop_recording()
        logger.info("Mock audio recorder closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

    @staticmethod
    def list_devices() -> list:
        """List mock devices.

        Returns:
            List with one fake device
        """
        return [{"name": "Mock Audio Device", "index": 0, "channels": 1}]
