"""Utilities for validating and normalizing ASR transcription text."""

from __future__ import annotations

import re
__all__ = ["normalize_transcription_text", "should_ignore_transcription"]

# Regular expression that collapses whitespace characters
_WHITESPACE_RE = re.compile(r"\s+")
# Characters that we treat as separators when estimating word count
_PUNCTUATION_SEPARATORS = str.maketrans({
    "，": " ",
    "。": " ",
    "！": " ",
    "？": " ",
    ",": " ",
    ".": " ",
    "!": " ",
    "?": " ",
    "；": " ",
    ";": " ",
})


def normalize_transcription_text(text: str | None) -> str:
    """Return a trimmed, single-spaced transcription string.

    Args:
        text: Raw transcription string (may be ``None`` or contain newlines)

    Returns:
        Normalized string with surrounding whitespace removed and internal
        whitespace collapsed to single spaces. ``""`` if input is falsy.
    """

    if not text:
        return ""

    normalized = text.strip().replace("\u3000", " ")  # replace ideographic spaces
    normalized = _WHITESPACE_RE.sub(" ", normalized)
    return normalized.strip()


def _count_non_space_characters(text: str) -> int:
    """Count alphanumeric characters, ignoring whitespace and punctuation."""

    return len([ch for ch in text if ch.isalnum()])


def _estimate_word_count(text: str) -> int:
    """Best-effort estimate of word count for languages using spaces."""

    cleaned = text.translate(_PUNCTUATION_SEPARATORS)
    return len([token for token in cleaned.split(" ") if token])


def should_ignore_transcription(
    text: str,
    max_characters: int = 2,
    max_words: int = 3,
) -> bool:
    """Decide whether a transcription is too short to forward to the LLM.

    Args:
        text: Normalized transcription string
        max_characters: Maximum number of characters (after removing whitespace)
            that should be ignored for non-space-delimited languages (e.g. Chinese)
        max_words: Maximum token count (space-delimited) that should be ignored
            for space-delimited languages (e.g. English)

    Returns:
        ``True`` if the transcription should be ignored due to insufficient
        content, otherwise ``False``.
    """

    if not text:
        return True

    non_space_chars = _count_non_space_characters(text)
    if non_space_chars <= max_characters:
        return True

    if any(ch.isalpha() and ch.isascii() for ch in text):
        if _estimate_word_count(text) <= max_words:
            return True

    return False
