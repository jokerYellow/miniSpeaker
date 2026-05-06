"""Logging utilities for voice assistant.

Provides structured logging with rotation and module-level loggers.
"""

import logging
from pathlib import Path
from typing import Any
from logging.handlers import RotatingFileHandler


def setup_logger(
    name: str,
    log_file: str,
    level: str = "INFO",
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 10,
    console: bool = True,
) -> logging.Logger:
    """Set up a logger with file rotation.

    Args:
        name: Logger name (usually module name)
        log_file: Path to log file
        level: Log level (DEBUG, INFO, WARNING, ERROR)
        max_bytes: Maximum log file size before rotation
        backup_count: Number of backup files to keep
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))

    # Avoid duplicate handlers
    if logger.handlers:
        return logger

    # Create log directory if it doesn't exist
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    # File handler with rotation
    file_handler = RotatingFileHandler(
        log_file, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
    )

    console_handler = None

    # Set formatters
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    file_formatter = logging.Formatter(log_format, datefmt="%Y-%m-%d %H:%M:%S")
    console_formatter = file_formatter

    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    if console:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """Get a logger for a module.

    Args:
        name: Module name (use __name__)

    Returns:
        Logger instance
    """
    return logging.getLogger(name)


def log_with_context(logger: logging.Logger, level: str, message: str, **kwargs: Any):
    """Log a message with additional context.

    Args:
        logger: Logger instance
        level: Log level (debug, info, warning, error)
        message: Log message
        **kwargs: Additional context to include in log
    """
    log_func = getattr(logger, level.lower())
    if kwargs:
        context_str = " | ".join(f"{k}={v}" for k, v in kwargs.items())
        log_func(f"{message} | {context_str}")
    else:
        log_func(message)
