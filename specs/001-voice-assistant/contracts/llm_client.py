"""
LLM Client Contract

Purpose: 定义大模型客户端的抽象接口
Location: src/services/llm_client.py
"""

from abc import ABC, abstractmethod
from typing import Optional, List
from dataclasses import dataclass
import time


@dataclass
class Message:
    """对话消息
    
    Attributes:
        role: 角色 ("system"、"user"、"assistant")
        content: 消息内容
        timestamp: 消息时间戳（Unix时间）
        token_count: 预估token数（可选）
    """
    role: str
    content: str
    timestamp: float = 0.0
    token_count: Optional[int] = None
    
    def __post_init__(self):
        """验证和初始化"""
        if self.role not in ["system", "user", "assistant"]:
            raise ValueError(f"role必须是system/user/assistant之一，当前值: {self.role}")
        if not self.timestamp:
            self.timestamp = time.time()


@dataclass
class LLMResponse:
    """LLM响应结果
    
    Attributes:
        content: 回复内容
        model: 使用的模型名称
        finish_reason: 完成原因 ("stop"、"length"、"error"等)
        input_tokens: 输入token数
        output_tokens: 输出token数
        latency_ms: 请求延迟（毫秒）
    """
    content: str
    model: str
    finish_reason: str = "stop"
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0


class LLMClientInterface(ABC):
    """大模型客户端抽象接口
    
    职责：
    - 管理API连接
    - 发送对话消息
    - 处理流式/非流式响应
    - 重试和错误处理
    
    实现类：
    - DeepSeekClient: DeepSeek API客户端
    - OpenAIClient: OpenAI API客户端
    - MockLLMClient: Mock实现（测试用）
    """
    
    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout: int = 60,
        max_retries: int = 3
    ):
        """初始化客户端
        
        Args:
            api_key: API密钥
            base_url: API基础URL
            model: 模型名称
            timeout: 请求超时时间（秒）
            max_retries: 最大重试次数
            
        Raises:
            ValueError: 参数格式不正确
        """
        pass
    
    @abstractmethod
    def chat(
        self,
        messages: List[Message],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None
    ) -> LLMResponse:
        """发送对话请求（同步）
        
        Args:
            messages: 对话历史消息列表
            temperature: 随机性参数 (0.0-2.0)
            max_tokens: 最大生成token数
            
        Returns:
            LLM响应结果
            
        Raises:
            APIError: API调用失败
            TimeoutError: 请求超时
            RateLimitError: 速率限制
            AuthenticationError: 认证失败
        """
        pass
    
    @abstractmethod
    def test_connection(self) -> bool:
        """测试API连接
        
        Returns:
            连接成功返回True，否则False
        """
        pass
    
    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """估算文本的token数
        
        Args:
            text: 输入文本
            
        Returns:
            预估的token数
        """
        pass
    
    @abstractmethod
    def get_model_info(self) -> dict:
        """获取模型信息
        
        Returns:
            包含模型名称、上下文长度等信息的字典
        """
        pass
    
    @abstractmethod
    def close(self) -> None:
        """关闭连接并释放资源"""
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
with DeepSeekClient(
    api_key="sk-xxxxx",
    base_url="https://api.deepseek.com/v1",
    model="deepseek-chat",
    timeout=60,
    max_retries=3
) as client:
    # 测试连接
    if not client.test_connection():
        raise ConnectionError("无法连接到API")
    
    # 发送对话
    messages = [
        Message(role="system", content="你是一个智能助手"),
        Message(role="user", content="你好，请介绍一下自己")
    ]
    response = client.chat(messages, temperature=0.7)
    print(f"回复: {response.content}")
    print(f"耗时: {response.latency_ms}ms")
    print(f"Token消耗: {response.input_tokens} + {response.output_tokens}")

# 方式2: 手动管理
client = DeepSeekClient(
    api_key="sk-xxxxx",
    base_url="https://api.deepseek.com/v1",
    model="deepseek-chat"
)
try:
    messages = [Message(role="user", content="你好")]
    response = client.chat(messages)
    print(response.content)
finally:
    client.close()
"""
