"""Audio player driver using pygame mixer.

Implements hardware abstraction for audio playback with support for
Bluetooth and local audio devices.
"""

import logging
import time
import os
import sys
from pathlib import Path
from typing import Optional, Callable
from enum import Enum
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class PlaybackState(Enum):
    """Playback state enumeration."""
    IDLE = "idle"
    LOADING = "loading"
    PLAYING = "playing"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class AudioPlaybackInfo:
    """Current playback information."""
    state: PlaybackState
    file_path: Optional[Path] = None
    position: float = 0.0  # Current position in seconds
    duration: float = 0.0  # Total duration in seconds
    volume: float = 0.8    # Current volume (0.0-1.0)
    error_message: Optional[str] = None


class AudioFormatError(Exception):
    """Raised when audio format is not supported."""
    pass


class AudioPlayer:
    """Audio player using pygame mixer for cross-platform playback."""

    def __init__(self, audio_device: Optional[str] = None):
        """Initialize audio player.

        Args:
            audio_device: Optional audio device name (for PulseAudio/ALSA)
        """
        self._current_file: Optional[Path] = None
        self._state = PlaybackState.IDLE
        self._volume = 0.8
        self._callback: Optional[Callable[[], None]] = None
        self._initialized = False
        
        # Set audio device if specified (for Bluetooth output)
        if audio_device:
            if "SDL_AUDIODRIVER" in os.environ:
                logger.info(
                    "Audio device requested (%s), preserving existing SDL_AUDIODRIVER=%s",
                    audio_device,
                    os.environ["SDL_AUDIODRIVER"],
                )
            elif sys.platform.startswith("linux"):
                os.environ["SDL_AUDIODRIVER"] = "pulseaudio"
                logger.info(f"Audio device set to: {audio_device}")
            else:
                logger.info(
                    "Audio device requested (%s), but PulseAudio override is skipped on %s",
                    audio_device,
                    sys.platform,
                )
        
        self._init_mixer()

    def _init_mixer(self):
        """Initialize pygame mixer."""
        try:
            import pygame
            pygame.mixer.init(
                frequency=24000,  # Sample rate
                size=-16,         # 16-bit signed
                channels=2,       # Stereo
                buffer=1024       # Buffer size
            )
            self._initialized = True
            logger.info("Pygame mixer initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize pygame mixer: {e}")
            self._state = PlaybackState.ERROR
            raise

    def load(self, audio_file: Path) -> bool:
        """Load audio file for playback.

        Args:
            audio_file: Path to audio file (mp3, wav, ogg)

        Returns:
            True if loaded successfully, False otherwise

        Raises:
            FileNotFoundError: If audio file does not exist
            AudioFormatError: If file format is not supported
        """
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_file}")

        try:
            import pygame
            self._state = PlaybackState.LOADING
            pygame.mixer.music.load(str(audio_file))
            self._current_file = audio_file
            self._state = PlaybackState.IDLE
            logger.debug(f"Loaded audio file: {audio_file}")
            return True
        except pygame.error as e:
            self._state = PlaybackState.ERROR
            raise AudioFormatError(f"Failed to load audio: {e}") from e

    def play(self, loops: int = 0) -> bool:
        """Start playing loaded audio.

        Args:
            loops: Number of times to loop (0=play once, -1=loop forever)

        Returns:
            True if playback started, False if no audio loaded or error
        """
        if self._current_file is None:
            logger.warning("No audio file loaded")
            return False

        try:
            import pygame
            pygame.mixer.music.play(loops=loops)
            self._state = PlaybackState.PLAYING
            logger.info(f"Playing audio: {self._current_file.name}")
            return True
        except pygame.error as e:
            logger.error(f"Failed to play audio: {e}")
            self._state = PlaybackState.ERROR
            return False

    def pause(self) -> None:
        """Pause current playback."""
        try:
            import pygame
            pygame.mixer.music.pause()
            self._state = PlaybackState.PAUSED
            logger.debug("Playback paused")
        except Exception as e:
            logger.error(f"Failed to pause: {e}")

    def resume(self) -> None:
        """Resume paused playback."""
        try:
            import pygame
            pygame.mixer.music.unpause()
            self._state = PlaybackState.PLAYING
            logger.debug("Playback resumed")
        except Exception as e:
            logger.error(f"Failed to resume: {e}")

    def stop(self) -> None:
        """Stop playback and reset position to beginning."""
        try:
            import pygame
            pygame.mixer.music.stop()
            self._state = PlaybackState.STOPPED
            logger.debug("Playback stopped")
        except Exception as e:
            logger.error(f"Failed to stop: {e}")

    def set_volume(self, volume: float) -> None:
        """Set playback volume.

        Args:
            volume: Volume level (0.0=silent, 1.0=maximum)
        """
        try:
            import pygame
            self._volume = max(0.0, min(1.0, volume))
            pygame.mixer.music.set_volume(self._volume)
            logger.debug(f"Volume set to: {self._volume:.2f}")
        except Exception as e:
            logger.error(f"Failed to set volume: {e}")

    def get_volume(self) -> float:
        """Get current volume level.

        Returns:
            Volume level (0.0-1.0)
        """
        try:
            import pygame
            return pygame.mixer.music.get_volume()
        except Exception as e:
            logger.error(f"Failed to get volume: {e}")
            return self._volume

    def is_playing(self) -> bool:
        """Check if audio is currently playing.

        Returns:
            True if playing, False otherwise
        """
        try:
            import pygame
            return pygame.mixer.music.get_busy()
        except Exception as e:
            logger.error(f"Failed to check playing state: {e}")
            return False

    def get_position(self) -> float:
        """Get current playback position.

        Returns:
            Position in seconds
        """
        try:
            import pygame
            # pygame returns position in milliseconds
            pos_ms = pygame.mixer.music.get_pos()
            return pos_ms / 1000.0 if pos_ms >= 0 else 0.0
        except Exception as e:
            logger.error(f"Failed to get position: {e}")
            return 0.0

    def get_state(self) -> AudioPlaybackInfo:
        """Get current playback state information.

        Returns:
            AudioPlaybackInfo object with current state
        """
        # Update state based on actual playback status
        if self.is_playing():
            self._state = PlaybackState.PLAYING
        elif self._state == PlaybackState.PLAYING:
            # Was playing but now stopped
            self._state = PlaybackState.IDLE

        return AudioPlaybackInfo(
            state=self._state,
            file_path=self._current_file,
            position=self.get_position(),
            volume=self.get_volume()
        )

    def cleanup(self) -> None:
        """Release audio resources and cleanup."""
        try:
            import pygame
            pygame.mixer.music.stop()
            pygame.mixer.quit()
            self._initialized = False
            logger.info("Audio player cleaned up")
        except Exception as e:
            logger.error(f"Failed to cleanup: {e}")

    def on_playback_finished(self, callback: Callable[[], None]) -> None:
        """Register callback for playback finished event.

        Args:
            callback: Function to call when playback finishes
        """
        self._callback = callback

    def wait_until_finished(self, check_interval: float = 0.1) -> None:
        """Block until playback finishes.

        Args:
            check_interval: Time in seconds between status checks
        """
        while self.is_playing():
            time.sleep(check_interval)
        
        # Trigger callback if registered
        if self._callback:
            self._callback()
