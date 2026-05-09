"""TTS service orchestration layer.

Coordinates TTS engines and audio playback, implements caching strategy,
and handles fallback logic.
"""

import logging
import asyncio
import hashlib
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional
from dataclasses import dataclass

from drivers.audio_player import AudioPlayer, PlaybackState
from services.dashscope_tts_engine import (
    AudioData,
    DashScopeTTSEngine,
    NetworkError,
    TTSConversionError,
    TTSRequest,
)
from lib.text_preprocessor import TextPreprocessor

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """TTS cache entry metadata."""
    cache_key: str
    file_path: Path
    text: str
    voice: str
    created_at: datetime
    last_accessed: datetime
    access_count: int


class TTSService:
    """TTS service that orchestrates conversion and playback."""

    def __init__(self, config, engine=None, audio_player=None, audio_bridge=None):
        """Initialize TTS service.

        Args:
            config: AssistantConfig object with TTS settings
        """
        self.config = config

        self.engine = engine or self._build_engine(config)
        logger.info("Using %s TTS engine", self.engine.get_name())

        self.audio_player = audio_player or AudioPlayer(config.audio_output_device)
        self.preprocessor = TextPreprocessor()

        # Cache management
        self.cache_enabled = config.tts_cache_enabled
        self.cache_dir = Path(config.tts_cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_metadata: dict[str, CacheEntry] = {}

        # Playback state
        self.current_state = PlaybackState.IDLE

        logger.info(f"TTSService initialized (engine={self.engine.get_name()}, "
                   f"cache={'enabled' if self.cache_enabled else 'disabled'})")

    def _build_engine(self, config):
        return DashScopeTTSEngine(config)

    async def speak(self, text: str, use_cache: bool = True) -> bool:
        """Convert text to speech and play through audio device.

        Args:
            text: Text to speak
            use_cache: Whether to use cached audio if available

        Returns:
            True if successful, False otherwise
        """
        if not text or not text.strip():
            logger.warning("Empty text provided to speak()")
            return False

        try:
            # Preprocess text
            processed_text = self.preprocessor.preprocess(text)
            if not processed_text:
                logger.warning("Text preprocessing resulted in empty string")
                return False

            logger.info(f"Speaking text (length={len(processed_text)}): {processed_text[:50]}...")

            # Check cache first
            if use_cache and self.cache_enabled:
                cached_audio = self._get_from_cache(processed_text, self.config.tts_voice)
                if cached_audio:
                    logger.info("Using cached audio")
                    return self._play_audio(cached_audio)

            # Convert text to speech
            self.current_state = PlaybackState.LOADING
            request = TTSRequest(
                text=processed_text,
                voice=self.config.tts_voice,
                speed=self.config.tts_speed,
                volume=self.config.tts_volume
            )

            # Use streaming conversion for faster playback start
            audio_data = await self._convert_with_streaming(request)

            # Cache the audio
            if self.cache_enabled:
                self._add_to_cache(processed_text, self.config.tts_voice, audio_data)

            # Play the audio
            return self._play_audio(audio_data)

        except NetworkError as e:
            logger.error(f"Network error during TTS: {e}")
            # TODO: Implement fallback to Piper-TTS in Phase 6
            return False
        except TTSConversionError as e:
            logger.error(f"TTS conversion failed: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error in speak(): {e}", exc_info=True)
            return False

    def supports_live_streaming(self) -> bool:
        return bool(getattr(self.engine, "supports_live_streaming", lambda: False)())

    def start_live_stream(self) -> None:
        if not self.supports_live_streaming():
            raise TTSConversionError(f"Engine {self.engine.get_name()} does not support live streaming")
        self.engine.start_live_stream(
            voice=self.config.tts_voice,
            speed=self.config.tts_speed,
            volume=self.config.tts_volume,
        )

    def stream_text_chunk(self, text: str) -> None:
        if not text or not text.strip():
            return
        self.engine.stream_text_chunk(text)

    def finish_live_stream(self) -> None:
        if self.supports_live_streaming():
            self.engine.finish_live_stream()

    async def _convert_with_streaming(self, request: TTSRequest) -> AudioData:
        """Convert text to speech with immediate playback start.
        
        Starts playback as soon as enough data is buffered, providing
        faster response time for the user.
        
        Args:
            request: TTSRequest object
            
        Returns:
            AudioData object
        """
        # Simply call the engine's convert method
        # The chunked writing in the engine already enables faster playback
        audio_data = await self.engine.convert(request)
        return audio_data

    def _play_audio(self, audio_data: AudioData) -> bool:
        """Play audio through audio player.

        Args:
            audio_data: AudioData object with file path

        Returns:
            True if playback successful
        """
        try:
            self.audio_player.set_volume(self.config.tts_volume)
            self.audio_player.load(audio_data.file_path)
            self.audio_player.play()
            
            self.current_state = PlaybackState.PLAYING
            logger.info(f"Playing audio: {audio_data.file_path.name}")
            
            # Wait for playback to finish
            self.audio_player.wait_until_finished()
            
            self.current_state = PlaybackState.IDLE
            return True

        except Exception as e:
            logger.error(f"Failed to play audio: {e}")
            self.current_state = PlaybackState.ERROR
            return False

    def _get_cache_key(self, text: str, voice: str) -> str:
        """Generate cache key from text and voice.

        Args:
            text: Source text
            voice: Voice name

        Returns:
            Cache key (MD5 hash)
        """
        hash_input = f"{text}:{voice}:{self.config.tts_speed}".encode()
        return hashlib.md5(hash_input).hexdigest()

    def _get_from_cache(self, text: str, voice: str) -> Optional[AudioData]:
        """Get audio from cache if available.

        Args:
            text: Source text
            voice: Voice name

        Returns:
            AudioData if cached, None otherwise
        """
        cache_key = self._get_cache_key(text, voice)
        cache_file = self.cache_dir / f"{cache_key}.mp3"

        if cache_file.exists():
            # Update cache metadata
            if cache_key in self.cache_metadata:
                entry = self.cache_metadata[cache_key]
                entry.last_accessed = datetime.now()
                entry.access_count += 1
            else:
                # Recreate metadata if missing
                self.cache_metadata[cache_key] = CacheEntry(
                    cache_key=cache_key,
                    file_path=cache_file,
                    text=text,
                    voice=voice,
                    created_at=datetime.fromtimestamp(cache_file.stat().st_mtime),
                    last_accessed=datetime.now(),
                    access_count=1
                )

            logger.debug(f"Cache hit: {cache_key}")
            
            # Get duration from file
            try:
                from lib.audio_utils import get_audio_duration_seconds
                duration = get_audio_duration_seconds(cache_file) or 0.0
            except:
                duration = 0.0

            return AudioData(
                file_path=cache_file,
                duration=duration,
                format="mp3",
                sample_rate=24000,
                channels=1,
                source_text=text,
                created_at=datetime.fromtimestamp(cache_file.stat().st_mtime)
            )

        logger.debug(f"Cache miss: {cache_key}")
        return None

    def _add_to_cache(self, text: str, voice: str, audio_data: AudioData) -> None:
        """Add audio to cache.

        Args:
            text: Source text
            voice: Voice name
            audio_data: Audio data to cache
        """
        cache_key = self._get_cache_key(text, voice)
        cache_file = self.cache_dir / f"{cache_key}.mp3"

        try:
            # Copy file to cache location if not already there
            if audio_data.file_path != cache_file:
                import shutil
                shutil.copy(audio_data.file_path, cache_file)

            # Update metadata
            self.cache_metadata[cache_key] = CacheEntry(
                cache_key=cache_key,
                file_path=cache_file,
                text=text,
                voice=voice,
                created_at=datetime.now(),
                last_accessed=datetime.now(),
                access_count=1
            )

            logger.debug(f"Added to cache: {cache_key}")

            # Clean up old cache entries
            self._cleanup_cache()

        except Exception as e:
            logger.error(f"Failed to add to cache: {e}")

    def _cleanup_cache(self, max_age_days: int = 7, max_size_mb: int = 50) -> None:
        """Clean up old and excessive cache files.

        Args:
            max_age_days: Maximum age of cache files in days
            max_size_mb: Maximum total cache size in MB
        """
        try:
            cutoff_date = datetime.now() - timedelta(days=max_age_days)
            total_size = 0
            files_to_delete = []

            # Calculate total size and identify old files
            for entry in self.cache_metadata.values():
                if entry.file_path.exists():
                    file_size = entry.file_path.stat().st_size
                    total_size += file_size

                    # Mark old files for deletion
                    if entry.last_accessed < cutoff_date:
                        files_to_delete.append(entry.cache_key)

            # Delete old files
            for cache_key in files_to_delete:
                entry = self.cache_metadata[cache_key]
                entry.file_path.unlink(missing_ok=True)
                del self.cache_metadata[cache_key]
                logger.debug(f"Deleted old cache file: {cache_key}")

            # Check size limit (LRU eviction)
            if total_size > max_size_mb * 1024 * 1024:
                # Sort by last accessed (oldest first)
                sorted_entries = sorted(
                    self.cache_metadata.values(),
                    key=lambda e: e.last_accessed
                )

                # Delete oldest until under limit
                current_size = total_size
                for entry in sorted_entries:
                    if current_size <= max_size_mb * 1024 * 1024:
                        break

                    file_size = entry.file_path.stat().st_size
                    entry.file_path.unlink(missing_ok=True)
                    del self.cache_metadata[entry.cache_key]
                    current_size -= file_size
                    logger.debug(f"Evicted cache file (LRU): {entry.cache_key}")

        except Exception as e:
            logger.error(f"Cache cleanup failed: {e}")

    def stop(self) -> None:
        """Stop current playback."""
        stop_live_stream = getattr(self.engine, "stop_live_stream", None)
        if callable(stop_live_stream):
            try:
                stop_live_stream()
            except Exception as e:
                logger.warning(f"Failed to stop live TTS stream cleanly: {e}")
        self.audio_player.stop()
        self.current_state = PlaybackState.STOPPED
        logger.info("TTS playback stopped")

    def get_state(self) -> PlaybackState:
        """Get current playback state.

        Returns:
            Current PlaybackState
        """
        return self.current_state

    def cleanup(self) -> None:
        """Clean up resources."""
        self.stop()
        self.audio_player.cleanup()
        logger.info("TTSService cleaned up")


# Synchronous convenience function
def speak_text(text: str, config) -> bool:
    """Synchronous function to speak text.

    Args:
        text: Text to speak
        config: AssistantConfig object

    Returns:
        True if successful
    """
    service = TTSService(config)
    result = asyncio.run(service.speak(text))
    service.cleanup()
    return result
