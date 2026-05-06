"""Terminal display utilities for voice assistant.

Provides colored output and status indicators for terminal UI.
"""

from typing import Optional

# ANSI color codes
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"

# Colors
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
CYAN = "\033[36m"
RED = "\033[31m"
MAGENTA = "\033[35m"


def print_header():
    """Print application header."""
    print(f"\n{BOLD}{CYAN}{'=' * 60}{RESET}")
    print(f"{BOLD}{CYAN}   语音助手 (豆包)  - Voice Assistant{RESET}")
    print(f"{BOLD}{CYAN}{'=' * 60}{RESET}\n")


def print_status(message: str, status_type: str = "info"):
    """Print status message with appropriate styling.

    Args:
        message: Message to display
        status_type: Type of status (info, success, warning, error)
    """
    icons = {
        "info": "ℹ",
        "success": "✓",
        "warning": "⚠",
        "error": "✗",
        "waiting": "⏳",
        "listening": "🎤",
        "thinking": "💭",
    }

    colors = {
        "info": BLUE,
        "success": GREEN,
        "warning": YELLOW,
        "error": RED,
        "waiting": CYAN,
        "listening": MAGENTA,
        "thinking": YELLOW,
    }

    icon = icons.get(status_type, "•")
    color = colors.get(status_type, RESET)

    print(f"{color}{icon} {message}{RESET}")


def show_transcription(text: str, duration: float):
    """Display transcription result.

    Args:
        text: Transcribed text
        duration: Processing duration
    """
    print(f"\n{BOLD}{BLUE}您说：{RESET}{text}")
    print(f"{DIM}(识别耗时: {duration:.1f}秒){RESET}\n")


def show_llm_response(response: str, latency: int, tokens: int):
    """Display LLM response.

    Args:
        response: Response text
        latency: Response latency in ms
        tokens: Token count
    """
    print(f"{BOLD}{GREEN}助手：{RESET}{response}")
    print(f"{DIM}(响应时间: {latency}ms, Token数: {tokens}){RESET}\n")


def show_error(error_type: str, message: str, suggestion: Optional[str] = None):
    """Display error message.

    Args:
        error_type: Type of error
        message: Error message
        suggestion: Optional suggestion for fixing
    """
    print(f"\n{BOLD}{RED}✗ {error_type}{RESET}")
    print(f"  {message}")

    if suggestion:
        print(f"  {YELLOW}💡 建议: {suggestion}{RESET}")

    print()


def show_session_ready():
    """Display realtime session ready message."""
    print(f"{DIM}实时会话进行中，按 Ctrl+C 结束{RESET}")


def show_separator():
    """Display separator line."""
    print(f"{DIM}{'─' * 60}{RESET}")


def clear_line():
    """Clear current line (for updating status)."""
    print("\033[2K\r", end="")


def show_conversation_summary(round_count: int, updated_at: str):
    """Display conversation summary.

    Args:
        round_count: Number of conversation rounds
        updated_at: Last update timestamp
    """
    print(f"\n{DIM}对话轮次: {round_count} | 最后更新: {updated_at}{RESET}")


def show_context_trimmed(removed_count: int):
    """Display context trimming notification.

    Args:
        removed_count: Number of messages removed
    """
    print(f"{YELLOW}📝 对话历史已整理，移除了 {removed_count} 条旧消息{RESET}")
