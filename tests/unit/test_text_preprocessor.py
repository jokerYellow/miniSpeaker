"""Unit tests for TextPreprocessor."""

import pytest
from src.lib.text_preprocessor import TextPreprocessor


@pytest.fixture
def preprocessor():
    """Create TextPreprocessor instance for tests."""
    return TextPreprocessor()


class TestNormalizeNumbers:
    """Tests for normalize_numbers method."""

    def test_single_digit(self, preprocessor):
        """Test single digit conversion."""
        assert preprocessor.normalize_numbers("今天5度") == "今天五度"
        assert preprocessor.normalize_numbers("第1名") == "第一名"

    def test_two_digits(self, preprocessor):
        """Test two digit conversion."""
        assert preprocessor.normalize_numbers("今天25度") == "今天二十五度"
        assert preprocessor.normalize_numbers("买了15个") == "买了十五个"
        assert preprocessor.normalize_numbers("只有10个") == "只有十个"

    def test_large_numbers(self, preprocessor):
        """Test large numbers are converted digit by digit."""
        result = preprocessor.normalize_numbers("电话123")
        assert result == "电话一二三"
        
        result = preprocessor.normalize_numbers("房号2048")
        assert result == "房号二零四八"

    def test_zero(self, preprocessor):
        """Test zero conversion."""
        assert preprocessor.normalize_numbers("温度0度") == "温度零度"

    def test_multiple_numbers(self, preprocessor):
        """Test multiple numbers in same text."""
        result = preprocessor.normalize_numbers("从8点到12点")
        assert result == "从八点到十二点"

    def test_no_numbers(self, preprocessor):
        """Test text without numbers unchanged."""
        text = "今天天气很好"
        assert preprocessor.normalize_numbers(text) == text


class TestOptimizePunctuation:
    """Tests for optimize_punctuation method."""

    def test_excessive_dots(self, preprocessor):
        """Test excessive dots removal."""
        assert preprocessor.optimize_punctuation("你好......") == "你好。"
        assert preprocessor.optimize_punctuation("等等...") == "等等。"

    def test_remove_quotes(self, preprocessor):
        """Test quote removal."""
        result = preprocessor.optimize_punctuation('他说："你好"')
        assert '"' not in result
        assert '"' not in result

    def test_normalize_dashes(self, preprocessor):
        """Test dash normalization."""
        result = preprocessor.optimize_punctuation("第一—第二")
        assert "—" not in result
        assert "，" in result

    def test_excessive_exclamation(self, preprocessor):
        """Test excessive exclamation marks."""
        assert "！！" not in preprocessor.optimize_punctuation("太好了！！！")

    def test_empty_text(self, preprocessor):
        """Test empty text handling."""
        assert preprocessor.optimize_punctuation("") == ""
        assert preprocessor.optimize_punctuation("   ") == ""


class TestSegmentLongText:
    """Tests for segment_long_text method."""

    def test_short_text_no_split(self, preprocessor):
        """Test short text returns single segment."""
        text = "这是一个短句子。"
        segments = preprocessor.segment_long_text(text, max_length=100)
        assert len(segments) == 1
        assert segments[0] == text

    def test_split_by_period(self, preprocessor):
        """Test splitting by period."""
        text = "第一句。第二句。第三句。"
        segments = preprocessor.segment_long_text(text, max_length=10)
        assert len(segments) == 3

    def test_split_by_question_mark(self, preprocessor):
        """Test splitting by question mark."""
        text = "你好吗？我很好。"
        segments = preprocessor.segment_long_text(text, max_length=10)
        assert len(segments) == 2

    def test_respect_max_length(self, preprocessor):
        """Test segments respect max length."""
        text = "第一句。" * 50  # Long text
        segments = preprocessor.segment_long_text(text, max_length=100)
        for segment in segments:
            assert len(segment) <= 100

    def test_empty_text(self, preprocessor):
        """Test empty text returns empty list."""
        segments = preprocessor.segment_long_text("")
        assert len(segments) == 0 or segments == [""]


class TestPreprocess:
    """Tests for full preprocess pipeline."""

    def test_full_pipeline(self, preprocessor):
        """Test full preprocessing pipeline."""
        input_text = "今天25度...很热！！"
        result = preprocessor.preprocess(input_text)
        
        # Should convert numbers
        assert "二十五" in result
        # Should normalize punctuation
        assert "。" in result
        assert "..." not in result

    def test_empty_input(self, preprocessor):
        """Test empty input returns empty string."""
        assert preprocessor.preprocess("") == ""
        assert preprocessor.preprocess("   ") == ""

    def test_complex_text(self, preprocessor):
        """Test complex text with multiple features."""
        input_text = '温度30度，湿度80%...他说："太热了！！！"'
        result = preprocessor.preprocess(input_text)
        
        # Check transformations
        assert "三十" in result
        assert "八十" in result
        assert '"' not in result
        assert "..." not in result
