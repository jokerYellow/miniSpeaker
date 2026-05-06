"""Edge-TTS engine implementation.

Implements TTS engine interface using Microsoft Edge TTS service.
Provides cloud-based, high-quality Chinese text-to-speech conversion.
"""

import logging
import asyncio
import hashlib
from pathlib import Path
from datetime import datetime
from typing import AsyncIterator, Optional
from dataclasses import dataclass

import edge_tts

logger = logging.getLogger(__name__)


@dataclass
class TTSRequest:
    """TTS conversion request."""
    text: str
    voice: str = "zh-CN-XiaoxiaoNeural"
    speed: float = 1.0
    volume: float = 0.8
    format: str = "mp3"
    priority: int = 0

    def __post_init__(self):
        """Validate request parameters."""
        if not self.text or not self.text.strip():
            raise ValueError("Text cannot be empty")
        if not 0.5 <= self.speed <= 2.0:
            raise ValueError(f"Speed must be in [0.5, 2.0], got {self.speed}")
        if not 0.0 <= self.volume <= 1.0:
            raise ValueError(f"Volume must be in [0.0, 1.0], got {self.volume}")
        if self.format not in ["mp3", "wav", "ogg"]:
            raise ValueError(f"Unsupported format: {self.format}")


@dataclass
class AudioData:
    """Generated audio data."""
    file_path: Path
    duration: float
    format: str
    sample_rate: int
    channels: int
    source_text: str
    created_at: datetime
    bitrate: Optional[int] = None


class TTSConversionError(Exception):
    """Raised when TTS conversion fails."""
    pass


class NetworkError(Exception):
    """Raised when network is required but unavailable."""
    pass


class EdgeTTSEngine:
    """TTS engine implementation using Microsoft Edge TTS."""

    # Available Chinese voices
    CHINESE_VOICES = [
        "zh-CN-XiaoxiaoNeural",  # Female, friendly
        "zh-CN-YunxiNeural",     # Male, calm
        "zh-CN-YunyangNeural",   # Male, news anchor
        "zh-CN-XiaoyiNeural",    # Female, child
        "zh-CN-YunjianNeural",   # Male, sports
        "zh-CN-YunxiaNeural",    # Male, child
        "zh-CN-XiaochenNeural",  # Female, sweet
        "zh-CN-XiaohanNeural",   # Female, gentle
        "zh-CN-XiaomengNeural",  # Female, girl
        "zh-CN-XiaomoNeural",    # Female, mature
        "zh-CN-XiaoqiuNeural",   # Female, emotional
        "zh-CN-XiaoruiNeural",   # Female, young
        "zh-CN-XiaoshuangNeural", # Female, child
        "zh-CN-XiaoxuanNeural",  # Female, calm
        "zh-CN-XiaoyanNeural",   # Female, customer service
        "zh-CN-XiaoyouNeural",   # Female, child
        "zh-CN-YunfengNeural",   # Male, elder
        "zh-CN-YunhaoNeural",    # Male, advertisement
        "zh-CN-YunzeNeural",     # Male, deep voice
    ]

    def __init__(self, config=None):
        """Initialize Edge-TTS engine.

        Args:
            config: Optional configuration object with TTS settings
        """
        self.config = config
        logger.info("EdgeTTSEngine initialized")

    async def convert(self, request: TTSRequest) -> AudioData:
        """Convert text to speech audio file.

        Args:
            request: TTSRequest object containing text and conversion parameters

        Returns:
            AudioData object with generated audio file information

        Raises:
            TTSConversionError: If conversion fails
            NetworkError: If network is unavailable
        """
        try:
            # Check network availability
            if not self.is_available():
                raise NetworkError("Network unavailable for Edge-TTS")

            # Generate output path
            output_path = self._generate_output_path(request.text, request.voice)

            # Convert speed to Edge-TTS rate format (+/-X%)
            # Speed 1.0 = +0%, Speed 1.5 = +50%, Speed 0.5 = -50%
            rate_value = int((request.speed - 1.0) * 100)
            rate = f"{rate_value:+d}%" if rate_value != 0 else "+0%"
            
            # Convert volume to Edge-TTS format (+/-X%)
            # Volume 1.0 = +0%, Volume 0.8 = -20%, Volume 1.2 = +20%
            volume_value = int((request.volume - 1.0) * 100)
            volume_pct = f"{volume_value:+d}%" if volume_value != 0 else "+0%"

            logger.debug(f"Edge-TTS parameters: voice={request.voice}, rate={rate}, volume={volume_pct}")

            # Create Edge-TTS communicator
            communicate = edge_tts.Communicate(
                text=request.text,
                voice=request.voice,
                rate=rate,
                volume=volume_pct
            )

            # Save audio
            await communicate.save(str(output_path))

            # Get audio metadata using pydub
            try:
                from pydub import AudioSegment
                audio = AudioSegment.from_file(output_path)
                duration = len(audio) / 1000.0  # Convert ms to seconds
                sample_rate = audio.frame_rate
                channels = audio.channels
            except Exception as e:
                logger.warning(f"Failed to get audio metadata: {e}, using defaults")
                duration = 0.0
                sample_rate = 24000
                channels = 1

            audio_data = AudioData(
                file_path=output_path,
                duration=duration,
                format=request.format,
                sample_rate=sample_rate,
                channels=channels,
                source_text=request.text,
                created_at=datetime.now()
            )

            logger.info(f"TTS conversion complete: {output_path.name} ({duration:.2f}s)")
            return audio_data

        except edge_tts.exceptions.NoAudioReceived as e:
            logger.error(f"No audio received from Edge-TTS: {e}")
            raise TTSConversionError("No audio received") from e
        except Exception as e:
            logger.error(f"TTS conversion failed: {e}")
            raise TTSConversionError(f"Conversion failed: {e}") from e

    async def convert_stream(self, request: TTSRequest) -> AsyncIterator[bytes]:
        """Convert text to speech with streaming output.

        Args:
            request: TTSRequest object

        Yields:
            Audio data chunks as bytes

        Raises:
            TTSConversionError: If conversion fails
            NetworkError: If network is unavailable
        """
        try:
            if not self.is_available():
                raise NetworkError("Network unavailable for Edge-TTS")

            rate = f"{int((request.speed - 1) * 100):+d}%"
            volume_pct = f"{int((request.volume - 1) * 100):+d}%"

            communicate = edge_tts.Communicate(
                text=request.text,
                voice=request.voice,
                rate=rate,
                volume=volume_pct
            )

            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    yield chunk["data"]

        except Exception as e:
            logger.error(f"Streaming TTS failed: {e}")
            raise TTSConversionError(f"Streaming failed: {e}") from e

    def list_voices(self) -> list[str]:
        """List available Chinese voices.

        Returns:
            List of voice identifiers
        """
        return self.CHINESE_VOICES.copy()

    def is_available(self) -> bool:
        """Check if Edge-TTS engine is available.

        Returns:
            True if network is available, False otherwise
        """
        try:
            import requests
            response = requests.get("https://www.microsoft.com", timeout=2)
            return response.status_code == 200
        except Exception:
            return False

    def get_name(self) -> str:
        """Get the engine name.

        Returns:
            Engine identifier
        """
        return "edge-tts"

    def _generate_output_path(self, text: str, voice: str) -> Path:
        """Generate unique output path for audio file.

        Args:
            text: Source text
            voice: Voice name

        Returns:
            Path to output file
        """
        # Create hash of text and voice for unique filename
        hash_input = f"{text}:{voice}".encode()
        hash_hex = hashlib.md5(hash_input).hexdigest()[:16]
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"tts_{timestamp}_{hash_hex}.mp3"
        
        output_dir = Path("/tmp/tts_cache")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        return output_dir / filename


# Synchronous wrapper for easy use
def convert_text_to_speech(
    text: str,
    voice: str = "zh-CN-XiaoxiaoNeural",
    speed: float = 1.0,
    volume: float = 0.8,
    output_path: Optional[Path] = None
) -> Path:
    """Synchronous wrapper for text-to-speech conversion.

    Args:
        text: Text to convert
        voice: Voice name
        speed: Speech rate (0.5-2.0)
        volume: Volume level (0.0-1.0)
        output_path: Optional output path (auto-generated if None)

    Returns:
        Path to generated audio file

    Raises:
        TTSConversionError: If conversion fails
    """
    engine = EdgeTTSEngine()
    request = TTSRequest(text=text, voice=voice, speed=speed, volume=volume)
    
    audio_data = asyncio.run(engine.convert(request))
    return audio_data.file_path
