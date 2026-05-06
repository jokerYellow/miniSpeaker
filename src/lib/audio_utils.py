"""Audio utility functions.

Provides helpers for audio processing, file I/O, silence detection, and
TTS audio format conversion.
"""

import wave
import numpy as np
import logging
from pathlib import Path
from typing import Tuple, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


def save_audio_to_wav(
    audio_data: np.ndarray,
    file_path: str,
    sample_rate: int = 16000,
    channels: int = 1,
    sample_width: int = 2,
) -> str:
    """Save audio data to WAV file.

    Args:
        audio_data: Audio data as NumPy array
        file_path: Output file path
        sample_rate: Sample rate in Hz
        channels: Number of audio channels
        sample_width: Sample width in bytes (2 for int16)

    Returns:
        Absolute path to saved file
    """
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(sample_width)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio_data.tobytes())

    return str(path.absolute())


def load_audio_from_wav(file_path: str) -> Tuple[np.ndarray, int]:
    """Load audio data from WAV file.

    Args:
        file_path: Path to WAV file

    Returns:
        Tuple of (audio_data, sample_rate)
    """
    with wave.open(file_path, "rb") as wav_file:
        sample_rate = wav_file.getframerate()
        frames = wav_file.readframes(wav_file.getnframes())
        audio_data = np.frombuffer(frames, dtype=np.int16)

    return audio_data, sample_rate


def detect_silence(
    audio_data: np.ndarray, threshold: float = 0.01, min_silence_duration: float = 1.0
) -> bool:
    """Detect if audio contains silence at the end.

    Args:
        audio_data: Audio data as NumPy array
        threshold: RMS threshold for silence (0.0-1.0)
        min_silence_duration: Minimum silence duration in seconds

    Returns:
        True if silence detected, False otherwise
    """
    if len(audio_data) == 0:
        return True

    # Normalize audio to [-1, 1]
    audio_normalized = audio_data.astype(np.float32) / 32768.0

    # Calculate RMS (Root Mean Square) energy
    rms = np.sqrt(np.mean(audio_normalized**2))

    return rms < threshold


def calculate_duration(audio_data: np.ndarray, sample_rate: int) -> float:
    """Calculate audio duration in seconds.

    Args:
        audio_data: Audio data as NumPy array
        sample_rate: Sample rate in Hz

    Returns:
        Duration in seconds
    """
    return len(audio_data) / sample_rate


def generate_audio_filename(prefix: str = "recording", extension: str = "wav") -> str:
    """Generate a unique audio filename with timestamp.

    Args:
        prefix: Filename prefix
        extension: File extension (without dot)

    Returns:
        Filename string
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{prefix}_{timestamp}.{extension}"


def convert_to_mono(audio_data: np.ndarray, channels: int) -> np.ndarray:
    """Convert multi-channel audio to mono.

    Args:
        audio_data: Audio data as NumPy array
        channels: Number of channels in input

    Returns:
        Mono audio data
    """
    if channels == 1:
        return audio_data

    # Reshape to (samples, channels) and average
    reshaped = audio_data.reshape(-1, channels)
    return reshaped.mean(axis=1).astype(audio_data.dtype)


def normalize_audio(audio_data: np.ndarray) -> np.ndarray:
    """Normalize audio to [-1, 1] range.

    Args:
        audio_data: Audio data as NumPy array

    Returns:
        Normalized audio data
    """
    max_val = np.max(np.abs(audio_data))
    if max_val > 0:
        return audio_data.astype(np.float32) / max_val
    return audio_data.astype(np.float32)


# TTS-specific utilities

def convert_audio_format(
    input_path: Path,
    output_path: Path,
    target_format: str = "mp3",
    sample_rate: Optional[int] = None
) -> bool:
    """Convert audio file format using pydub.

    Args:
        input_path: Path to input audio file
        output_path: Path to output audio file
        target_format: Target format (mp3, wav, ogg)
        sample_rate: Target sample rate in Hz (None = keep original)

    Returns:
        True if conversion successful, False otherwise
    """
    try:
        from pydub import AudioSegment
        
        audio = AudioSegment.from_file(str(input_path))
        
        if sample_rate:
            audio = audio.set_frame_rate(sample_rate)
        
        audio.export(str(output_path), format=target_format)
        logger.debug(f"Converted {input_path} to {target_format} at {output_path}")
        return True
    except Exception as e:
        logger.error(f"Failed to convert audio format: {e}")
        return False


def adjust_audio_volume(
    input_path: Path,
    output_path: Path,
    volume_change_db: float
) -> bool:
    """Adjust audio volume in decibels.

    Args:
        input_path: Path to input audio file
        output_path: Path to output audio file
        volume_change_db: Volume change in dB (+/- values)

    Returns:
        True if adjustment successful, False otherwise
    """
    try:
        from pydub import AudioSegment
        
        audio = AudioSegment.from_file(str(input_path))
        adjusted = audio + volume_change_db
        adjusted.export(str(output_path), format=input_path.suffix[1:])
        logger.debug(f"Adjusted volume by {volume_change_db}dB: {output_path}")
        return True
    except Exception as e:
        logger.error(f"Failed to adjust volume: {e}")
        return False


def get_audio_duration_seconds(file_path: Path) -> Optional[float]:
    """Get audio file duration in seconds.

    Args:
        file_path: Path to audio file

    Returns:
        Duration in seconds, or None if error
    """
    try:
        from pydub import AudioSegment
        
        audio = AudioSegment.from_file(str(file_path))
        duration = len(audio) / 1000.0  # Convert ms to seconds
        return duration
    except Exception as e:
        logger.error(f"Failed to get audio duration: {e}")
        return None

