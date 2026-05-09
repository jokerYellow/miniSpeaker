"""
Unit tests for AudioPlayer (pygame-based audio playback driver).

Tests audio player functionality with mock audio files and pygame mixer.
"""

import os
import pytest
from unittest.mock import MagicMock, patch
from pathlib import Path

# Set SDL audio driver before importing pygame
os.environ['SDL_AUDIODRIVER'] = 'dummy'

from src.drivers.audio_player import AudioPlayer, PlaybackState, AudioPlaybackInfo, AudioFormatError


@pytest.fixture
def audio_player():
    """Create an AudioPlayer instance for testing."""
    player = AudioPlayer(audio_device="test_device")
    yield player
    player.cleanup()


@pytest.fixture
def mock_audio_file(tmp_path):
    """Create a temporary mock audio file."""
    audio_file = tmp_path / "test_audio.mp3"
    audio_file.write_text("fake audio data")
    return str(audio_file)


class TestAudioPlayerInitialization:
    """Test AudioPlayer initialization and cleanup."""
    
    def test_init_with_device_name(self):
        """Test initialization with specific device name."""
        player = AudioPlayer(audio_device="test_device")
        state_info = player.get_state()
        assert state_info.state == PlaybackState.IDLE
        player.cleanup()
    
    def test_init_without_device_name(self):
        """Test initialization with default device."""
        player = AudioPlayer()
        state_info = player.get_state()
        assert state_info.state == PlaybackState.IDLE
        player.cleanup()
    
    def test_cleanup_multiple_times(self, audio_player):
        """Test cleanup can be called multiple times safely."""
        audio_player.cleanup()
        audio_player.cleanup()  # Should not raise error


class TestAudioLoading:
    """Test audio file loading functionality."""
    
    @patch('pygame.mixer.music.load')
    def test_load_valid_file(self, mock_load, audio_player, mock_audio_file):
        """Test loading a valid audio file."""
        result = audio_player.load(Path(mock_audio_file))
        assert result is True
        mock_load.assert_called_once_with(mock_audio_file)
    
    def test_load_nonexistent_file(self, audio_player):
        """Test loading a non-existent file."""
        try:
            audio_player.load(Path("/nonexistent/file.mp3"))
            assert False, "Should raise FileNotFoundError"
        except FileNotFoundError:
            pass  # Expected behavior
    
    @patch('pygame.mixer.music.load')
    def test_load_updates_state(self, mock_load, audio_player, mock_audio_file):
        """Test that loading updates state correctly."""
        audio_player.load(Path(mock_audio_file))
        # State should be IDLE (ready to play) after successful load
        state_info = audio_player.get_state()
        assert state_info.state in [PlaybackState.IDLE, PlaybackState.LOADING]


class TestAudioPlayback:
    """Test audio playback control."""
    
    @patch('pygame.mixer.music.load')
    @patch('pygame.mixer.music.play')
    def test_play_after_load(self, mock_play, mock_load, audio_player, mock_audio_file):
        """Test playing audio after loading."""
        audio_player.load(Path(mock_audio_file))
        result = audio_player.play()
        assert result is True
        mock_play.assert_called_once()
    
    def test_play_without_load(self, audio_player):
        """Test playing without loading a file first."""
        result = audio_player.play()
        assert result is False
    
    @patch('pygame.mixer.music.load')
    @patch('pygame.mixer.music.play')
    def test_play_with_loops(self, mock_play, mock_load, audio_player, mock_audio_file):
        """Test playing with loop parameter."""
        audio_player.load(Path(mock_audio_file))
        audio_player.play(loops=3)
        mock_play.assert_called_with(loops=3)


class TestPlaybackControl:
    """Test playback control operations (pause, resume, stop)."""
    
    @patch('pygame.mixer.music.load')
    @patch('pygame.mixer.music.play')
    @patch('pygame.mixer.music.pause')
    def test_pause(self, mock_pause, mock_play, mock_load, audio_player, mock_audio_file):
        """Test pausing playback."""
        audio_player.load(Path(mock_audio_file))
        audio_player.play()
        audio_player.pause()
        mock_pause.assert_called_once()
    
    @patch('pygame.mixer.music.load')
    @patch('pygame.mixer.music.play')
    @patch('pygame.mixer.music.unpause')
    def test_resume(self, mock_unpause, mock_play, mock_load, audio_player, mock_audio_file):
        """Test resuming playback."""
        audio_player.load(Path(mock_audio_file))
        audio_player.play()
        audio_player.pause()
        audio_player.resume()
        mock_unpause.assert_called_once()
    
    @patch('pygame.mixer.music.load')
    @patch('pygame.mixer.music.play')
    @patch('pygame.mixer.music.stop')
    def test_stop(self, mock_stop, mock_play, mock_load, audio_player, mock_audio_file):
        """Test stopping playback."""
        audio_player.load(Path(mock_audio_file))
        audio_player.play()
        audio_player.stop()
        mock_stop.assert_called_once()
        state_info = audio_player.get_state()
        assert state_info.state == PlaybackState.STOPPED


class TestVolumeControl:
    """Test volume control functionality."""
    
    @patch('pygame.mixer.music.set_volume')
    def test_set_volume_valid(self, mock_set_volume, audio_player):
        """Test setting valid volume."""
        audio_player.set_volume(0.5)
        mock_set_volume.assert_called_once_with(0.5)
    
    @patch('pygame.mixer.music.set_volume')
    def test_set_volume_out_of_range(self, mock_set_volume, audio_player):
        """Test setting volume out of range [0.0, 1.0]."""
        # set_volume clamps values automatically, so no return value needed
        # Test that it clamps to valid range
        audio_player.set_volume(-0.5)
        # Volume should be clamped to 0.0
        mock_set_volume.assert_called_with(0.0)
        
        audio_player.set_volume(1.5)
        # Volume should be clamped to 1.0
        mock_set_volume.assert_called_with(1.0)
    
    @patch('pygame.mixer.music.get_volume', return_value=0.8)
    def test_get_volume(self, mock_get_volume, audio_player):
        """Test getting current volume."""
        volume = audio_player.get_volume()
        assert volume == 0.8
        mock_get_volume.assert_called_once()


class TestPlaybackState:
    """Test playback state tracking."""
    
    def test_initial_state(self, audio_player):
        """Test initial state is IDLE."""
        state_info = audio_player.get_state()
        assert state_info.state == PlaybackState.IDLE
    
    @patch('pygame.mixer.music.get_busy', return_value=True)
    def test_is_playing_true(self, mock_get_busy, audio_player):
        """Test is_playing returns True when audio is playing."""
        assert audio_player.is_playing() is True
    
    @patch('pygame.mixer.music.get_busy', return_value=False)
    def test_is_playing_false(self, mock_get_busy, audio_player):
        """Test is_playing returns False when audio is not playing."""
        assert audio_player.is_playing() is False


class TestPlaybackPosition:
    """Test playback position tracking."""
    
    @patch('pygame.mixer.music.get_pos', return_value=5000)
    def test_get_position(self, mock_get_pos, audio_player):
        """Test getting playback position."""
        position = audio_player.get_position()
        assert position == 5.0  # 5000ms = 5.0s
    
    @patch('pygame.mixer.music.get_pos', return_value=-1)
    def test_get_position_not_playing(self, mock_get_pos, audio_player):
        """Test get_position when not playing."""
        position = audio_player.get_position()
        assert position == 0.0


class TestWaitUntilFinished:
    """Test waiting for playback to finish."""
    
    @patch('pygame.mixer.music.get_busy', side_effect=[True, True, False])
    @patch('time.sleep')
    def test_wait_until_finished(self, mock_sleep, mock_get_busy, audio_player):
        """Test waiting for playback to complete."""
        audio_player.wait_until_finished(check_interval=0.1)
        assert mock_get_busy.call_count == 3

    @patch('pygame.mixer.music.get_busy', side_effect=[True, False])
    @patch('time.sleep')
    @patch('pygame.mixer.music.stop')
    def test_wait_until_finished_exits_after_stop(
        self,
        mock_stop,
        mock_sleep,
        mock_get_busy,
        audio_player,
    ):
        audio_player._state = PlaybackState.PLAYING
        audio_player.stop()
        audio_player.wait_until_finished(check_interval=0.1)

        mock_stop.assert_called_once()
        assert mock_get_busy.call_count == 2
        assert mock_sleep.call_count == 1


class TestAudioPlaybackInfo:
    """Test AudioPlaybackInfo dataclass."""
    
    def test_audio_playback_info_creation(self):
        """Test creating AudioPlaybackInfo."""
        info = AudioPlaybackInfo(
            state=PlaybackState.PLAYING,
            volume=0.8,
            position=5.5,
            file_path=Path("/tmp/test.mp3")
        )
        assert info.state == PlaybackState.PLAYING
        assert info.volume == 0.8
        assert info.position == 5.5
        assert info.file_path == Path("/tmp/test.mp3")


class TestErrorHandling:
    """Test error handling in audio playback."""
    
    @patch('pygame.mixer.music.load')
    def test_load_exception_handling(self, mock_load, audio_player, mock_audio_file):
        """Test exception handling during load."""
        # Simulate pygame.error by raising from the mock
        import pygame
        mock_load.side_effect = pygame.error("Pygame error")
        
        try:
            audio_player.load(Path(mock_audio_file))
            assert False, "Should raise AudioFormatError"
        except AudioFormatError:
            state_info = audio_player.get_state()
            assert state_info.state == PlaybackState.ERROR
    
    @patch('pygame.mixer.music.play')
    @patch('pygame.mixer.music.load')
    def test_play_exception_handling(self, mock_load, mock_play, audio_player, mock_audio_file):
        """Test exception handling during playback."""
        # Simulate pygame.error during playback
        import pygame
        mock_play.side_effect = pygame.error("Playback error")
        
        audio_player.load(Path(mock_audio_file))
        result = audio_player.play()
        assert result is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
