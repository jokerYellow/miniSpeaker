"""
Audio Player Interface Contract

This contract defines the abstract interface for audio playback hardware abstraction.
It decouples audio playback logic from specific hardware implementations, enabling
testing without physical audio devices and supporting multiple audio backends.

Author: Voice Assistant Project
Date: 2025-11-27
Version: 1.0
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional, Callable


class PlaybackState(Enum):
    """Playback state enumeration"""
    IDLE = "idle"
    LOADING = "loading"
    PLAYING = "playing"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class AudioPlaybackInfo:
    """Current playback information"""
    state: PlaybackState
    file_path: Optional[Path] = None
    position: float = 0.0  # Current position in seconds
    duration: float = 0.0  # Total duration in seconds
    volume: float = 0.8    # Current volume (0.0-1.0)
    error_message: Optional[str] = None


class AudioPlayer(ABC):
    """
    Abstract base class for audio playback hardware abstraction.
    
    Implementations:
    - PygameAudioPlayer: Uses pygame.mixer for cross-platform support
    - MockAudioPlayer: Mock implementation for testing without hardware
    """
    
    @abstractmethod
    def load(self, audio_file: Path) -> bool:
        """
        Load audio file for playback.
        
        Args:
            audio_file: Path to audio file (mp3, wav, ogg)
            
        Returns:
            True if loaded successfully, False otherwise
            
        Raises:
            FileNotFoundError: If audio file does not exist
            AudioFormatError: If file format is not supported
        """
        pass
    
    @abstractmethod
    def play(self, loops: int = 0) -> bool:
        """
        Start playing loaded audio.
        
        Args:
            loops: Number of times to loop (0=play once, -1=loop forever)
            
        Returns:
            True if playback started, False if no audio loaded or error
        """
        pass
    
    @abstractmethod
    def pause(self) -> None:
        """Pause current playback."""
        pass
    
    @abstractmethod
    def resume(self) -> None:
        """Resume paused playback."""
        pass
    
    @abstractmethod
    def stop(self) -> None:
        """Stop playback and reset position to beginning."""
        pass
    
    @abstractmethod
    def set_volume(self, volume: float) -> None:
        """
        Set playback volume.
        
        Args:
            volume: Volume level (0.0=silent, 1.0=maximum)
        """
        pass
    
    @abstractmethod
    def get_volume(self) -> float:
        """
        Get current volume level.
        
        Returns:
            Volume level (0.0-1.0)
        """
        pass
    
    @abstractmethod
    def is_playing(self) -> bool:
        """
        Check if audio is currently playing.
        
        Returns:
            True if playing, False otherwise
        """
        pass
    
    @abstractmethod
    def get_position(self) -> float:
        """
        Get current playback position.
        
        Returns:
            Position in seconds
        """
        pass
    
    @abstractmethod
    def get_state(self) -> AudioPlaybackInfo:
        """
        Get current playback state information.
        
        Returns:
            AudioPlaybackInfo object with current state
        """
        pass
    
    @abstractmethod
    def cleanup(self) -> None:
        """
        Release audio resources and cleanup.
        
        Should be called when player is no longer needed.
        """
        pass
    
    def on_playback_finished(self, callback: Callable[[], None]) -> None:
        """
        Register callback for playback finished event.
        
        Args:
            callback: Function to call when playback finishes
        """
        pass


class AudioFormatError(Exception):
    """Raised when audio format is not supported"""
    pass


# Usage Example
"""
# Implementing a concrete audio player:

import pygame
from pathlib import Path

class PygameAudioPlayer(AudioPlayer):
    def __init__(self):
        pygame.mixer.init(frequency=24000, size=-16, channels=2, buffer=512)
        self._current_file: Optional[Path] = None
        self._state = PlaybackState.IDLE
        
    def load(self, audio_file: Path) -> bool:
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_file}")
        
        try:
            pygame.mixer.music.load(str(audio_file))
            self._current_file = audio_file
            self._state = PlaybackState.IDLE
            return True
        except pygame.error as e:
            raise AudioFormatError(f"Failed to load audio: {e}")
    
    def play(self, loops: int = 0) -> bool:
        if self._current_file is None:
            return False
        
        try:
            pygame.mixer.music.play(loops=loops)
            self._state = PlaybackState.PLAYING
            return True
        except pygame.error:
            self._state = PlaybackState.ERROR
            return False
    
    def pause(self) -> None:
        pygame.mixer.music.pause()
        self._state = PlaybackState.PAUSED
    
    def resume(self) -> None:
        pygame.mixer.music.unpause()
        self._state = PlaybackState.PLAYING
    
    def stop(self) -> None:
        pygame.mixer.music.stop()
        self._state = PlaybackState.STOPPED
    
    def set_volume(self, volume: float) -> None:
        pygame.mixer.music.set_volume(max(0.0, min(1.0, volume)))
    
    def get_volume(self) -> float:
        return pygame.mixer.music.get_volume()
    
    def is_playing(self) -> bool:
        return pygame.mixer.music.get_busy()
    
    def get_position(self) -> float:
        return pygame.mixer.music.get_pos() / 1000.0  # Convert ms to seconds
    
    def get_state(self) -> AudioPlaybackInfo:
        return AudioPlaybackInfo(
            state=self._state,
            file_path=self._current_file,
            position=self.get_position(),
            volume=self.get_volume()
        )
    
    def cleanup(self) -> None:
        pygame.mixer.music.stop()
        pygame.mixer.quit()


# Mock implementation for testing:

class MockAudioPlayer(AudioPlayer):
    def __init__(self):
        self._state = PlaybackState.IDLE
        self._volume = 0.8
        self._position = 0.0
        self._loaded_file: Optional[Path] = None
        
    def load(self, audio_file: Path) -> bool:
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_file}")
        self._loaded_file = audio_file
        return True
    
    def play(self, loops: int = 0) -> bool:
        if self._loaded_file:
            self._state = PlaybackState.PLAYING
            return True
        return False
    
    def pause(self) -> None:
        self._state = PlaybackState.PAUSED
    
    def resume(self) -> None:
        self._state = PlaybackState.PLAYING
    
    def stop(self) -> None:
        self._state = PlaybackState.STOPPED
        self._position = 0.0
    
    def set_volume(self, volume: float) -> None:
        self._volume = max(0.0, min(1.0, volume))
    
    def get_volume(self) -> float:
        return self._volume
    
    def is_playing(self) -> bool:
        return self._state == PlaybackState.PLAYING
    
    def get_position(self) -> float:
        return self._position
    
    def get_state(self) -> AudioPlaybackInfo:
        return AudioPlaybackInfo(
            state=self._state,
            file_path=self._loaded_file,
            position=self._position,
            volume=self._volume
        )
    
    def cleanup(self) -> None:
        self._state = PlaybackState.IDLE
        self._loaded_file = None


# Using the player:
player = PygameAudioPlayer()
player.set_volume(0.8)
player.load(Path("/tmp/output.mp3"))
player.play()

while player.is_playing():
    state = player.get_state()
    print(f"Playing: {state.position:.1f}s")
    time.sleep(0.5)

player.cleanup()
"""
