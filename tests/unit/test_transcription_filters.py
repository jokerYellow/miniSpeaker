import pytest

from src.lib.transcription_filters import (
    normalize_transcription_text,
    should_ignore_transcription,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        (None, ""),
        ("", ""),
        ("  你好  世界  ", "你好 世界"),
        ("hello\nworld", "hello world"),
        ("\u3000中 文\u3000", "中 文"),
    ],
)
def test_normalize_transcription_text(raw, expected):
    assert normalize_transcription_text(raw) == expected


@pytest.mark.parametrize(
    "text, ignored",
    [
        ("", True),
        ("啊", True),
        ("好的", True),
        ("你好啊", False),
        ("hi", True),
        ("hello there", True),
        ("this is fine", True),
        ("stop!", True),
        ("stop right now", True),
    ],
)
def test_should_ignore_transcription(text, ignored):
    assert should_ignore_transcription(text) is ignored
