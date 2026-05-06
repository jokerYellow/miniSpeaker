"""Conversation logger for persistent storage.

Saves conversation interactions to JSON Lines format.
"""

import json
from pathlib import Path
from typing import Optional

from .data_models import ConversationLog, VoiceInteraction
from .logger import get_logger

logger = get_logger(__name__)


class ConversationLogger:
    """Logger for saving conversation interactions."""

    def __init__(self, log_path: str):
        """Initialize conversation logger.

        Args:
            log_path: Path to conversation log file (JSON Lines format)
        """
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        logger.info(f"Conversation logger initialized: {log_path}")

    def log_interaction(self, interaction: VoiceInteraction) -> None:
        """Log a voice interaction.

        Args:
            interaction: VoiceInteraction to log
        """
        try:
            log_entry = ConversationLog.from_interaction(interaction)
            self._append_to_file(log_entry.to_dict())
            logger.info(f"Logged interaction: {interaction.id}")

        except Exception as e:
            logger.error(f"Failed to log interaction: {e}")

    def log_custom_event(
        self,
        event_type: str,
        data: dict,
        interaction_id: Optional[str] = None,
    ) -> None:
        """Log a custom event.

        Args:
            event_type: Type of event
            data: Event data
            interaction_id: Optional interaction ID
        """
        try:
            log_entry = {
                "event_type": event_type,
                "interaction_id": interaction_id,
                "timestamp": data.get("timestamp", ""),
                "data": data,
            }
            self._append_to_file(log_entry)
            logger.info(f"Logged custom event: {event_type}")

        except Exception as e:
            logger.error(f"Failed to log custom event: {e}")

    def _append_to_file(self, data: dict) -> None:
        """Append JSON object to log file.

        Args:
            data: Dictionary to append as JSON
        """
        with open(self.log_path, "a", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
            f.write("\n")

    def read_recent(self, limit: int = 10) -> list:
        """Read recent log entries.

        Args:
            limit: Maximum number of entries to return

        Returns:
            List of log entry dictionaries
        """
        if not self.log_path.exists():
            return []

        entries = []
        with open(self.log_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        entries.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue

        return entries[-limit:]

    def clear_log(self) -> None:
        """Clear log file."""
        if self.log_path.exists():
            self.log_path.unlink()
        logger.info("Conversation log cleared")
