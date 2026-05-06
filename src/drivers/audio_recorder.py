"""Audio recorder implementation using sounddevice.

Provides real-time audio recording with the AudioRecorder interface.
"""

import uuid
from typing import Optional
from datetime import datetime
import numpy as np
import sounddevice as sd

from lib.exceptions import AudioDeviceError
from lib.data_models import AudioRecording
from lib.logger import get_logger

logger = get_logger(__name__)


class SoundDeviceRecorder:
    """Audio recorder using sounddevice library."""

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        device_index: Optional[int] = None,
    ):
        """Initialize audio recorder.

        Args:
            sample_rate: Sample rate in Hz
            channels: Number of audio channels
            device_index: Audio device index (None for default)

        Raises:
            AudioDeviceError: If device initialization fails
        """
        self.sample_rate = sample_rate
        self.channels = channels
        self.device_index = device_index
        self._recording = False
        self._audio_buffer = []

        # Verify device is available
        try:
            if device_index is not None:
                device_info = sd.query_devices(device_index)
                logger.info(f"Using audio device: {device_info['name']}")
        except Exception as e:
            raise AudioDeviceError(f"Audio device {device_index} not available: {e}")

    def start_recording(self) -> None:
        """Start recording audio.

        Raises:
            RuntimeError: If already recording
            AudioDeviceError: If device fails
        """
        if self._recording:
            raise RuntimeError("Already recording")

        self._audio_buffer = []
        self._recording = True
        logger.info("Started recording")

    def stop_recording(self) -> np.ndarray:
        """Stop recording and return audio data.

        Returns:
            Audio data as NumPy array

        Raises:
            RuntimeError: If not recording
        """
        if not self._recording:
            raise RuntimeError("Not currently recording")

        self._recording = False
        audio_data = np.concatenate(self._audio_buffer) if self._audio_buffer else np.array([])
        logger.info(f"Stopped recording, captured {len(audio_data)} samples")
        return audio_data

    def record(self, duration: float) -> np.ndarray:
        """Record audio for specified duration (blocking).

        Args:
            duration: Recording duration in seconds

        Returns:
            Audio data as NumPy array

        Raises:
            ValueError: If duration <= 0
            AudioDeviceError: If recording fails
        """
        if duration <= 0:
            raise ValueError(f"duration must be > 0, got {duration}")

        try:
            logger.info(f"Recording for {duration} seconds...")
            audio_data = sd.rec(
                int(duration * self.sample_rate),
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="int16",
                device=self.device_index,
            )
            sd.wait()  # Wait for recording to complete
            logger.info(f"Recording complete: {len(audio_data)} samples")
            return audio_data.flatten()
        except Exception as e:
            raise AudioDeviceError(f"Recording failed: {e}")

    def record_with_callback(
        self, duration: float, callback=None
    ) -> AudioRecording:
        """Record audio and create AudioRecording object.

        Args:
            duration: Recording duration in seconds
            callback: Optional callback function called during recording

        Returns:
            AudioRecording object
        """
        start_time = datetime.now()
        audio_data = self.record(duration)
        actual_duration = (datetime.now() - start_time).total_seconds()

        recording = AudioRecording(
            id=str(uuid.uuid4()),
            audio_data=audio_data,
            duration=actual_duration,
            sample_rate=self.sample_rate,
            channels=self.channels,
            format="int16",
            file_path=None,
            timestamp=start_time,
        )

        return recording

    def stream_chunks(self, chunk_duration: float = 0.8):
        """Yield fixed-size audio chunks for realtime streaming."""
        if chunk_duration <= 0:
            raise ValueError("chunk_duration must be positive")

        chunk_samples = int(chunk_duration * self.sample_rate)
        if chunk_samples <= 0:
            raise ValueError("chunk_duration too small for current sample rate")

        logger.info(
            "Starting realtime audio stream (chunk_duration=%.2fs, samples=%s)",
            chunk_duration,
            chunk_samples,
        )

        try:
            with sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="int16",
                device=self.device_index,
                blocksize=chunk_samples,
            ) as stream:
                while True:
                    chunk, overflowed = stream.read(chunk_samples)
                    if overflowed:
                        logger.warning("Realtime audio buffer overflow detected")
                    yield chunk.flatten().copy()
        except Exception as exc:
            raise AudioDeviceError(f"Realtime audio streaming failed: {exc}") from exc

    def is_recording(self) -> bool:
        """Check if currently recording."""
        return self._recording

    def close(self) -> None:
        """Close device and release resources."""
        if self._recording:
            self.stop_recording()
        logger.info("Audio recorder closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

    @staticmethod
    def list_devices() -> list:
        """List available audio devices.

        Returns:
            List of device info dictionaries
        """
        return sd.query_devices()
