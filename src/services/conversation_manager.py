"""Conversation manager for multi-turn dialogue.

Manages conversation history with sliding window strategy.
"""

import json
import uuid
from pathlib import Path
from typing import Optional, List
from datetime import datetime

from lib.data_models import Conversation, Message
from lib.logger import get_logger

logger = get_logger(__name__)


class InMemoryConversationManager:
    """In-memory conversation manager with optional persistence."""

    def __init__(
        self,
        max_history_rounds: int = 10,
        storage_path: Optional[str] = None,
    ):
        """Initialize conversation manager.

        Args:
            max_history_rounds: Maximum conversation rounds to keep
            storage_path: Optional path for saving conversations

        Raises:
            ValueError: If max_history_rounds <= 0
        """
        if max_history_rounds <= 0:
            raise ValueError(f"max_history_rounds must be > 0, got {max_history_rounds}")

        self.max_history_rounds = max_history_rounds
        self.storage_path = storage_path
        self.conversations = {}

        logger.info(f"Conversation manager initialized (max_history: {max_history_rounds})")

    def create_conversation(
        self,
        system_prompt: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> Conversation:
        """Create new conversation.

        Args:
            system_prompt: Optional system prompt
            metadata: Optional metadata dict

        Returns:
            New Conversation instance
        """
        conversation = Conversation(
            id=str(uuid.uuid4()),
            messages=[],
            created_at=datetime.now(),
            updated_at=datetime.now(),
            max_history=self.max_history_rounds,
            metadata=metadata or {},
        )

        # Add system message if provided
        if system_prompt:
            system_message = Message(
                role="system",
                content=system_prompt,
                timestamp=datetime.now(),
            )
            conversation.add_message(system_message)

        self.conversations[conversation.id] = conversation
        logger.info(f"Created conversation: {conversation.id}")

        return conversation

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        token_count: Optional[int] = None,
    ) -> None:
        """Add message to conversation.

        Args:
            conversation_id: Conversation ID
            role: Message role (user/assistant)
            content: Message content
            token_count: Optional token count

        Raises:
            ValueError: If conversation doesn't exist or role invalid
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            raise ValueError(f"Conversation not found: {conversation_id}")

        if role not in ["user", "assistant"]:
            raise ValueError(f"role must be user/assistant, got {role}")

        metadata = {"token_count": token_count} if token_count else None
        message = Message(
            role=role,
            content=content,
            timestamp=datetime.now(),
            metadata=metadata,
        )

        conversation.add_message(message)
        logger.info(f"Added {role} message to conversation {conversation_id}")

        # Auto-trim if needed
        if conversation.get_round_count() > self.max_history_rounds:
            self.trim_history(conversation_id)

    def get_conversation(self, conversation_id: str) -> Optional[Conversation]:
        """Get conversation by ID.

        Args:
            conversation_id: Conversation ID

        Returns:
            Conversation or None if not found
        """
        return self.conversations.get(conversation_id)

    def get_messages_for_llm(
        self,
        conversation_id: str,
        include_system: bool = True,
    ) -> List[Message]:
        """Get messages formatted for LLM API (with sliding window).

        Args:
            conversation_id: Conversation ID
            include_system: Include system message

        Returns:
            List of messages

        Raises:
            ValueError: If conversation doesn't exist
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            raise ValueError(f"Conversation not found: {conversation_id}")

        messages = []

        # Add system message first if requested
        if include_system:
            system_messages = [m for m in conversation.messages if m.role == "system"]
            messages.extend(system_messages)

        # Add recent user/assistant messages (sliding window)
        user_assistant_messages = [
            m for m in conversation.messages if m.role in ["user", "assistant"]
        ]

        # Keep last N rounds (each round = user + assistant pair)
        max_messages = self.max_history_rounds * 2
        if len(user_assistant_messages) > max_messages:
            user_assistant_messages = user_assistant_messages[-max_messages:]

        messages.extend(user_assistant_messages)

        return messages

    def trim_history(self, conversation_id: str) -> int:
        """Trim conversation history (apply sliding window).

        Args:
            conversation_id: Conversation ID

        Returns:
            Number of messages removed

        Raises:
            ValueError: If conversation doesn't exist
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            raise ValueError(f"Conversation not found: {conversation_id}")

        # Keep system messages
        system_messages = [m for m in conversation.messages if m.role == "system"]
        user_assistant_messages = [
            m for m in conversation.messages if m.role in ["user", "assistant"]
        ]

        # Keep last N rounds
        max_messages = self.max_history_rounds * 2
        removed_count = 0

        if len(user_assistant_messages) > max_messages:
            removed_count = len(user_assistant_messages) - max_messages
            user_assistant_messages = user_assistant_messages[-max_messages:]

        conversation.messages = system_messages + user_assistant_messages

        if removed_count > 0:
            logger.info(f"Trimmed {removed_count} messages from conversation {conversation_id}")

        return removed_count

    def clear_conversation(self, conversation_id: str) -> None:
        """Clear conversation history (keep system prompt).

        Args:
            conversation_id: Conversation ID

        Raises:
            ValueError: If conversation doesn't exist
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            raise ValueError(f"Conversation not found: {conversation_id}")

        # Keep only system messages
        system_messages = [m for m in conversation.messages if m.role == "system"]
        cleared_count = len(conversation.messages) - len(system_messages)

        conversation.messages = system_messages
        conversation.updated_at = datetime.now()

        logger.info(f"Cleared {cleared_count} messages from conversation {conversation_id}")

    def delete_conversation(self, conversation_id: str) -> bool:
        """Delete conversation.

        Args:
            conversation_id: Conversation ID

        Returns:
            True if deleted, False if not found
        """
        if conversation_id in self.conversations:
            del self.conversations[conversation_id]
            logger.info(f"Deleted conversation: {conversation_id}")
            return True
        return False

    def list_conversations(self, limit: int = 10) -> List[Conversation]:
        """List conversations sorted by update time.

        Args:
            limit: Maximum number to return

        Returns:
            List of conversations
        """
        conversations = sorted(
            self.conversations.values(),
            key=lambda c: c.updated_at,
            reverse=True,
        )
        return conversations[:limit]

    def save_to_disk(self, conversation_id: str, file_path: str) -> None:
        """Save conversation to JSON file.

        Args:
            conversation_id: Conversation ID
            file_path: Output file path

        Raises:
            ValueError: If conversation doesn't exist
            IOError: If write fails
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            raise ValueError(f"Conversation not found: {conversation_id}")

        try:
            path = Path(file_path)
            path.parent.mkdir(parents=True, exist_ok=True)

            data = {
                "id": conversation.id,
                "created_at": conversation.created_at.isoformat(),
                "updated_at": conversation.updated_at.isoformat(),
                "max_history": conversation.max_history,
                "metadata": conversation.metadata,
                "messages": [
                    {
                        "role": m.role,
                        "content": m.content,
                        "timestamp": m.timestamp.isoformat(),
                        "metadata": m.metadata,
                    }
                    for m in conversation.messages
                ],
            }

            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            logger.info(f"Saved conversation to {file_path}")

        except Exception as e:
            raise IOError(f"Failed to save conversation: {e}")

    def close(self) -> None:
        """Close manager and release resources."""
        logger.info("Conversation manager closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
