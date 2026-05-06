"""
Wake Word Detector Contract

Purpose: 定义唤醒词检测器的抽象接口
Location: src/drivers/wake_word_detector.py
"""

from abc import ABC, abstractmethod
from typing import Optional, Callable
from dataclasses import dataclass
from datetime import datetime


@dataclass
class WakeWordEvent:
    """唤醒词检测事件
    
    Attributes:
        keyword: 检测到的唤醒词
        confidence: 置信度 (0.0-1.0)
        timestamp: 检测时间
        audio_start_index: 音频开始位置（采样点索引）
    """
    keyword: str
    confidence: float
    timestamp: datetime
    audio_start_index: Optional[int] = None
    
    def __post_init__(self):
        """验证数据"""
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence必须在[0.0, 1.0]范围内，当前值: {self.confidence}")


class WakeWordDetectorInterface(ABC):
    """唤醒词检测器抽象接口
    
    职责：
    - 初始化唤醒词引擎
    - 启动/停止实时检测
    - 触发回调通知
    - 管理检测阈值
    
    实现类：
    - PorcupineDetector: 使用Porcupine引擎
    - PocketsphinxDetector: 使用Pocketsphinx引擎
    - MockWakeWordDetector: Mock实现（测试用）
    """
    
    def __init__(
        self,
        keyword: str,
        model_path: Optional[str] = None,
        sensitivity: float = 0.5
    ):
        """初始化检测器
        
        Args:
            keyword: 唤醒词（如"豆包"）
            model_path: 模型文件路径（可选）
            sensitivity: 灵敏度 (0.0-1.0，越高越灵敏，误报越多)
            
        Raises:
            FileNotFoundError: 模型文件不存在
            ValueError: sensitivity超出范围
        """
        pass
    
    @abstractmethod
    def start(self, callback: Callable[[WakeWordEvent], None]) -> None:
        """启动实时检测（非阻塞）
        
        Args:
            callback: 检测到唤醒词时的回调函数
            
        Raises:
            RuntimeError: 已在运行中
            AudioDeviceError: 音频设备不可用
        """
        pass
    
    @abstractmethod
    def stop(self) -> None:
        """停止检测
        
        Raises:
            RuntimeError: 未在运行中
        """
        pass
    
    @abstractmethod
    def is_running(self) -> bool:
        """检查是否正在检测"""
        pass
    
    @abstractmethod
    def set_sensitivity(self, sensitivity: float) -> None:
        """动态调整灵敏度
        
        Args:
            sensitivity: 新的灵敏度值 (0.0-1.0)
            
        Raises:
            ValueError: sensitivity超出范围
        """
        pass
    
    @abstractmethod
    def close(self) -> None:
        """释放资源（停止检测并清理）"""
        pass
    
    def __enter__(self):
        """Context manager支持"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager支持"""
        self.close()


# 使用示例
"""
def on_wake_word_detected(event: WakeWordEvent):
    print(f"检测到唤醒词: {event.keyword}")
    print(f"置信度: {event.confidence:.2f}")
    print(f"时间: {event.timestamp}")

# 方式1: Context manager
with PorcupineDetector(keyword="豆包", sensitivity=0.7) as detector:
    detector.start(callback=on_wake_word_detected)
    # ... 主循环
    detector.stop()

# 方式2: 手动管理
detector = PorcupineDetector(
    keyword="豆包",
    model_path="/path/to/doubao.ppn",
    sensitivity=0.7
)
try:
    detector.start(callback=on_wake_word_detected)
    # ... 持续运行
finally:
    detector.close()
"""
