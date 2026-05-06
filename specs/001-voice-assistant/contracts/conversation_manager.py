"""
Conversation Manager Contract

Purpose: 定义对话管理器的抽象接口
Location: src/services/conversation_manager.py
"""

from abc import ABC, abstractmethod
from typing import List, Optional
from dataclasses import dataclass, field
from datetime import datetime
import uuid


@dataclass
class Conversation:
    """对话会话
    
    Attributes:
        id: 会话唯一ID
        messages: 消息列表
        created_at: 创建时间
        updated_at: 最后更新时间
        max_history: 最大保留消息轮次（1轮 = user + assistant）
        metadata: 会话元数据（如标签、摘要等）
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    messages: List['Message'] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    max_history: int = 10
    metadata: dict = field(default_factory=dict)
    
    def get_message_count(self) -> int:
        """获取消息数量"""
        return len(self.messages)
    
    def get_round_count(self) -> int:
        """获取对话轮数（user-assistant对）"""
        return sum(1 for msg in self.messages if msg.role == "user")
    
    def get_total_tokens(self) -> int:
        """获取总token数（预估）"""
        return sum(msg.token_count or 0 for msg in self.messages)


class ConversationManagerInterface(ABC):
    """对话管理器抽象接口
    
    职责：
    - 创建和管理对话会话
    - 添加消息到会话
    - 实现滑动窗口策略
    - 提供对话上下文
    - 持久化对话历史
    
    实现类：
    - InMemoryConversationManager: 内存存储
    - SQLiteConversationManager: SQLite存储
    - MockConversationManager: Mock实现（测试用）
    """
    
    def __init__(
        self,
        max_history_rounds: int = 10,
        storage_path: Optional[str] = None
    ):
        """初始化管理器
        
        Args:
            max_history_rounds: 最大保留对话轮次（滑动窗口大小）
            storage_path: 存储路径（可选，用于持久化）
            
        Raises:
            ValueError: max_history_rounds <= 0
        """
        pass
    
    @abstractmethod
    def create_conversation(
        self,
        system_prompt: Optional[str] = None,
        metadata: Optional[dict] = None
    ) -> Conversation:
        """创建新对话会话
        
        Args:
            system_prompt: 系统提示词（可选）
            metadata: 会话元数据（可选）
            
        Returns:
            新创建的对话会话
        """
        pass
    
    @abstractmethod
    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        token_count: Optional[int] = None
    ) -> None:
        """添加消息到会话
        
        Args:
            conversation_id: 会话ID
            role: 消息角色 ("user"、"assistant")
            content: 消息内容
            token_count: token数（可选）
            
        Raises:
            ValueError: conversation_id不存在或role不合法
        """
        pass
    
    @abstractmethod
    def get_conversation(self, conversation_id: str) -> Optional[Conversation]:
        """获取指定会话
        
        Args:
            conversation_id: 会话ID
            
        Returns:
            会话对象，不存在返回None
        """
        pass
    
    @abstractmethod
    def get_messages_for_llm(
        self,
        conversation_id: str,
        include_system: bool = True
    ) -> List['Message']:
        """获取用于LLM的消息列表（应用滑动窗口）
        
        Args:
            conversation_id: 会话ID
            include_system: 是否包含system消息
            
        Returns:
            消息列表（已应用滑动窗口策略）
            
        Raises:
            ValueError: conversation_id不存在
        """
        pass
    
    @abstractmethod
    def trim_history(self, conversation_id: str) -> int:
        """修剪会话历史（应用滑动窗口）
        
        Args:
            conversation_id: 会话ID
            
        Returns:
            被删除的消息数量
            
        Raises:
            ValueError: conversation_id不存在
        """
        pass
    
    @abstractmethod
    def clear_conversation(self, conversation_id: str) -> None:
        """清空会话历史（保留会话ID和系统提示）
        
        Args:
            conversation_id: 会话ID
            
        Raises:
            ValueError: conversation_id不存在
        """
        pass
    
    @abstractmethod
    def delete_conversation(self, conversation_id: str) -> bool:
        """删除会话
        
        Args:
            conversation_id: 会话ID
            
        Returns:
            删除成功返回True，会话不存在返回False
        """
        pass
    
    @abstractmethod
    def list_conversations(self, limit: int = 10) -> List[Conversation]:
        """列出所有会话（按更新时间倒序）
        
        Args:
            limit: 返回数量限制
            
        Returns:
            会话列表
        """
        pass
    
    @abstractmethod
    def save_to_disk(self, conversation_id: str, file_path: str) -> None:
        """将会话保存到磁盘
        
        Args:
            conversation_id: 会话ID
            file_path: 保存文件路径
            
        Raises:
            ValueError: conversation_id不存在
            IOError: 写入失败
        """
        pass
    
    @abstractmethod
    def close(self) -> None:
        """关闭管理器并释放资源"""
        pass
    
    def __enter__(self):
        """Context manager支持"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager支持"""
        self.close()


# 使用示例
"""
from contracts.llm_client import Message

# 方式1: Context manager
with InMemoryConversationManager(
    max_history_rounds=10
) as manager:
    # 创建会话
    conv = manager.create_conversation(
        system_prompt="你是一个智能助手",
        metadata={"user": "alice"}
    )
    
    # 添加消息
    manager.add_message(conv.id, "user", "你好", token_count=5)
    manager.add_message(conv.id, "assistant", "你好！有什么可以帮助你的吗？", token_count=15)
    
    # 获取对话上下文（用于LLM）
    messages = manager.get_messages_for_llm(conv.id)
    # 发送到LLM...
    
    # 修剪历史（超过10轮后自动触发）
    manager.trim_history(conv.id)
    
    # 保存到磁盘
    manager.save_to_disk(conv.id, "/tmp/conversation.json")

# 方式2: 持久化存储
manager = SQLiteConversationManager(
    max_history_rounds=10,
    storage_path="/data/conversations.db"
)
try:
    conv = manager.create_conversation()
    manager.add_message(conv.id, "user", "今天天气怎么样？")
    # 即使程序重启，数据仍然保留
finally:
    manager.close()
"""
