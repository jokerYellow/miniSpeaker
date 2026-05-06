"""
TTS Engine Interface Contract

This contract defines the abstract interface that all TTS engine implementations
must adhere to. It ensures modularity and allows easy switching between different
TTS backends (Edge-TTS, Piper-TTS, etc.).

Author: Voice Assistant Project
Date: 2025-11-27
Version: 1.0
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import AsyncIterator, Optional
from datetime import datetime


@dataclass
class TTSRequest:
    """TTS conversion request"""
    text: str
    voice: str = "zh-CN-XiaoxiaoNeural"
    speed: float = 1.0
    volume: float = 0.8
    format: str = "mp3"
    priority: int = 0
    
    def __post_init__(self):
        """Validate request parameters"""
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
    """Generated audio data"""
    file_path: Path
    duration: float
    format: str
    sample_rate: int
    channels: int
    source_text: str
    created_at: datetime
    bitrate: Optional[int] = None


class TTSEngine(ABC):
    """
    Abstract base class for TTS engines.
    
    All TTS implementations (Edge-TTS, Piper-TTS, etc.) must inherit from this
    class and implement the required methods.
    """
    
    @abstractmethod
    async def convert(self, request: TTSRequest) -> AudioData:
        """
        Convert text to speech audio file.
        
        Args:
            request: TTSRequest object containing text and conversion parameters
            
        Returns:
            AudioData object with generated audio file information
            
        Raises:
            TTSConversionError: If conversion fails
            NetworkError: If network is required but unavailable (cloud TTS only)
            TimeoutError: If conversion exceeds timeout limit
        """
        pass
    
    @abstractmethod
    async def convert_stream(self, request: TTSRequest) -> AsyncIterator[bytes]:
        """
        Convert text to speech with streaming output.
        
        This allows audio playback to start before full conversion is complete,
        reducing perceived latency.
        
        Args:
            request: TTSRequest object
            
        Yields:
            Audio data chunks as bytes
            
        Raises:
            TTSConversionError: If conversion fails
            NetworkError: If network is unavailable (cloud TTS only)
        """
        pass
    
    @abstractmethod
    def list_voices(self) -> list[str]:
        """
        List available voices for this engine.
        
        Returns:
            List of voice identifiers (e.g., ["zh-CN-XiaoxiaoNeural", ...])
        """
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """
        Check if this engine is currently available.
        
        For cloud-based engines, this checks network connectivity.
        For local engines, this checks if required models are installed.
        
        Returns:
            True if engine is ready to use, False otherwise
        """
        pass
    
    @abstractmethod
    def get_name(self) -> str:
        """
        Get the engine name.
        
        Returns:
            Engine identifier (e.g., "edge-tts", "piper-tts")
        """
        pass


# Custom Exceptions

class TTSConversionError(Exception):
    """Raised when TTS conversion fails"""
    pass


class NetworkError(Exception):
    """Raised when network is required but unavailable"""
    pass


# Usage Example
"""
# Implementing a concrete TTS engine:

class EdgeTTSEngine(TTSEngine):
    def __init__(self, config: TTSConfig):
        self.config = config
        
    async def convert(self, request: TTSRequest) -> AudioData:
        import edge_tts
        output_path = Path(f"/tmp/tts_{uuid.uuid4().hex}.mp3")
        
        communicate = edge_tts.Communicate(
            text=request.text,
            voice=request.voice,
            rate=f"{int((request.speed - 1) * 100):+d}%",
            volume=f"{int((request.volume - 1) * 100):+d}%"
        )
        
        await communicate.save(str(output_path))
        
        # Get audio metadata
        audio = AudioSegment.from_file(output_path)
        
        return AudioData(
            file_path=output_path,
            duration=len(audio) / 1000.0,
            format=request.format,
            sample_rate=audio.frame_rate,
            channels=audio.channels,
            source_text=request.text,
            created_at=datetime.now()
        )
    
    async def convert_stream(self, request: TTSRequest) -> AsyncIterator[bytes]:
        import edge_tts
        communicate = edge_tts.Communicate(request.text, request.voice)
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                yield chunk["data"]
    
    def list_voices(self) -> list[str]:
        # Return Edge-TTS Chinese voices
        return [
            "zh-CN-XiaoxiaoNeural",
            "zh-CN-YunxiNeural",
            "zh-CN-YunyangNeural"
        ]
    
    def is_available(self) -> bool:
        # Check internet connectivity
        import requests
        try:
            requests.get("https://www.microsoft.com", timeout=2)
            return True
        except:
            return False
    
    def get_name(self) -> str:
        return "edge-tts"


# Using the engine:
engine = EdgeTTSEngine(config)
request = TTSRequest(text="你好,世界", voice="zh-CN-XiaoxiaoNeural")
audio = await engine.convert(request)
print(f"Generated audio: {audio.file_path}, duration: {audio.duration}s")
"""
