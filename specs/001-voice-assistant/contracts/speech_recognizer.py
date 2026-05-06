"""
Speech Recognizer Contract

Purpose: 定义语音识别器的抽象接口
Location: src/drivers/speech_recognizer.py
"""

from abc import ABC, abstractmethod
from typing import Optional
from dataclasses import dataclass
from pathlib import Path


@dataclass
class TranscriptionResult:
    """语音识别结果
    
    Attributes:
        text: 识别出的文本
        language: 识别的语言（ISO 639-1，如"zh"、"en"）
        confidence: 置信度 (0.0-1.0)，可选
        duration_ms: 音频时长（毫秒）
        processing_time_ms: 处理耗时（毫秒）
        model: 使用的模型名称
    """
    text: str
    language: str
    confidence: Optional[float] = None
    duration_ms: int = 0
    processing_time_ms: int = 0
    model: str = "unknown"
    
    def __post_init__(self):
        """验证数据"""
        if self.confidence is not None:
            if not 0.0 <= self.confidence <= 1.0:
                raise ValueError(f"confidence必须在[0.0, 1.0]范围内，当前值: {self.confidence}")


class SpeechRecognizerInterface(ABC):
    """语音识别器抽象接口
    
    职责：
    - 加载语音识别模型
    - 转录音频文件
    - 转录音频流数据
    - 处理多语言识别
    
    实现类：
    - WhisperCppRecognizer: 使用whisper.cpp本地识别
    - WhisperAPIRecognizer: 使用OpenAI Whisper API
    - MockSpeechRecognizer: Mock实现（测试用）
    """
    
    def __init__(
        self,
        model_path: str,
        language: Optional[str] = None,
        timeout: int = 30
    ):
        """初始化识别器
        
        Args:
            model_path: 模型文件路径或模型名称
            language: 强制指定语言（ISO 639-1），None表示自动检测
            timeout: 识别超时时间（秒）
            
        Raises:
            FileNotFoundError: 模型文件不存在
            ValueError: language格式不正确
        """
        pass
    
    @abstractmethod
    def transcribe(self, audio_path: Path) -> TranscriptionResult:
        """转录音频文件（同步）
        
        Args:
            audio_path: 音频文件路径（支持.wav, .mp3, .m4a等格式）
            
        Returns:
            识别结果
            
        Raises:
            FileNotFoundError: 音频文件不存在
            TimeoutError: 识别超时
            RecognitionError: 识别失败
        """
        pass
    
    @abstractmethod
    def transcribe_bytes(self, audio_data: bytes, format: str = "wav") -> TranscriptionResult:
        """转录音频字节数据（同步）
        
        Args:
            audio_data: 音频数据字节
            format: 音频格式（wav, mp3等）
            
        Returns:
            识别结果
            
        Raises:
            ValueError: format不支持
            TimeoutError: 识别超时
            RecognitionError: 识别失败
        """
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """检查识别器是否可用（模型已加载）"""
        pass
    
    @abstractmethod
    def get_supported_languages(self) -> list[str]:
        """获取支持的语言列表
        
        Returns:
            语言代码列表（ISO 639-1），如["zh", "en", "ja"]
        """
        pass
    
    @abstractmethod
    def close(self) -> None:
        """释放资源（卸载模型）"""
        pass
    
    def __enter__(self):
        """Context manager支持"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager支持"""
        self.close()


# 使用示例
"""
# 方式1: Context manager
with WhisperCppRecognizer(
    model_path="/path/to/ggml-base.bin",
    language="zh",
    timeout=30
) as recognizer:
    result = recognizer.transcribe(Path("/tmp/recording.wav"))
    print(f"识别结果: {result.text}")
    print(f"语言: {result.language}")
    print(f"耗时: {result.processing_time_ms}ms")

# 方式2: 直接使用音频数据
recognizer = WhisperCppRecognizer(model_path="/path/to/ggml-base.bin")
try:
    with open("/tmp/recording.wav", "rb") as f:
        audio_bytes = f.read()
    result = recognizer.transcribe_bytes(audio_bytes, format="wav")
    print(result.text)
finally:
    recognizer.close()
"""
