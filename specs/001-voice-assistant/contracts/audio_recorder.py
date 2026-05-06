"""
Audio Recorder Contract

Purpose: 定义音频录制器的抽象接口
Location: src/drivers/audio_recorder.py
"""

from abc import ABC, abstractmethod
from typing import Optional
import numpy as np
from dataclasses import dataclass


@dataclass
class AudioConfig:
    """音频配置参数"""
    sample_rate: int = 16000  # 采样率 (Hz)
    channels: int = 1         # 声道数
    dtype: str = 'int16'      # 数据类型
    chunk_size: int = 1024    # 缓冲区大小


class AudioRecorderInterface(ABC):
    """音频录制器抽象接口
    
    职责：
    - 初始化音频设备
    - 录制音频数据
    - 停止录音并返回数据
    - 优雅关闭设备
    
    实现类：
    - PyAudioRecorder: 使用PyAudio库
    - SoundDeviceRecorder: 使用sounddevice库
    - MockAudioRecorder: Mock实现（测试用）
    """
    
    def __init__(self, config: AudioConfig):
        """初始化录制器
        
        Args:
            config: 音频配置参数
            
        Raises:
            AudioDeviceError: 设备初始化失败
        """
        pass
    
    @abstractmethod
    def start_recording(self) -> None:
        """开始录音
        
        Raises:
            AudioDeviceError: 设备不可用
            RuntimeError: 已在录音中
        """
        pass
    
    @abstractmethod
    def stop_recording(self) -> np.ndarray:
        """停止录音并返回音频数据
        
        Returns:
            NumPy数组，形状为(n_samples,)或(n_samples, channels)
            
        Raises:
            RuntimeError: 未开始录音
        """
        pass
    
    @abstractmethod
    def record(self, duration: float) -> np.ndarray:
        """录制指定时长的音频（阻塞）
        
        Args:
            duration: 录制时长（秒）
            
        Returns:
            NumPy数组，包含录音数据
            
        Raises:
            AudioDeviceError: 设备错误
            ValueError: duration <= 0
        """
        pass
    
    @abstractmethod
    def is_recording(self) -> bool:
        """检查是否正在录音"""
        pass
    
    @abstractmethod
    def close(self) -> None:
        """关闭设备并释放资源"""
        pass
    
    def __enter__(self):
        """Context manager支持"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager支持"""
        self.close()


# 使用示例
"""
config = AudioConfig(sample_rate=16000, channels=1)

# 方式1: 阻塞录音
with PyAudioRecorder(config) as recorder:
    audio_data = recorder.record(duration=5.0)
    # 处理audio_data

# 方式2: 手动控制
recorder = SoundDeviceRecorder(config)
try:
    recorder.start_recording()
    # ... 等待一段时间或检测停顿
    audio_data = recorder.stop_recording()
finally:
    recorder.close()
"""
