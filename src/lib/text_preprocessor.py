"""Text preprocessing utilities for TTS.

Handles Chinese text normalization including number conversion,
punctuation optimization, and text segmentation for TTS engines.
"""

import re
import logging
from typing import List

logger = logging.getLogger(__name__)


class TextPreprocessor:
    """Preprocesses text for optimal TTS conversion."""

    # Chinese number mapping
    CHINESE_NUMBERS = {
        "0": "零", "1": "一", "2": "二", "3": "三", "4": "四",
        "5": "五", "6": "六", "7": "七", "8": "八", "9": "九"
    }

    def normalize_numbers(self, text: str) -> str:
        """Convert digits to Chinese pronunciation.

        Args:
            text: Input text with digits

        Returns:
            Text with digits converted to Chinese

        Examples:
            >>> preprocessor = TextPreprocessor()
            >>> preprocessor.normalize_numbers("今天温度25度")
            '今天温度二十五度'
            >>> preprocessor.normalize_numbers("电话123")
            '电话一二三'
        """
        def convert_number(match):
            num_str = match.group(0)
            num = int(num_str)
            
            # For numbers > 99, convert digit by digit (like phone numbers)
            if num > 99:
                return "".join(self.CHINESE_NUMBERS[d] for d in num_str)
            
            # For 0-99, convert naturally
            if num == 0:
                return "零"
            elif num < 10:
                return self.CHINESE_NUMBERS[num_str]
            elif num < 20:
                ones = num % 10
                return "十" + (self.CHINESE_NUMBERS[str(ones)] if ones > 0 else "")
            else:
                tens = num // 10
                ones = num % 10
                result = self.CHINESE_NUMBERS[str(tens)] + "十"
                if ones > 0:
                    result += self.CHINESE_NUMBERS[str(ones)]
                return result

        # Replace numbers with Chinese equivalents
        return re.sub(r'\d+', convert_number, text)

    def optimize_punctuation(self, text: str) -> str:
        """Optimize punctuation for natural speech.

        Args:
            text: Input text with punctuation

        Returns:
            Text with optimized punctuation

        Examples:
            >>> preprocessor = TextPreprocessor()
            >>> preprocessor.optimize_punctuation("你好......")
            '你好。'
            >>> preprocessor.optimize_punctuation('他说："你好"')
            '他说，你好'
        """
        # Remove excessive dots (replace ... with single period)
        text = re.sub(r'\.{2,}', '。', text)
        text = re.sub(r'…+', '。', text)
        
        # Normalize quotes (remove for TTS simplicity)
        text = text.replace('"', '').replace('"', '').replace('"', '')
        text = text.replace("'", '').replace("'", '').replace("'", '')
        
        # Normalize dashes
        text = re.sub(r'[-—–]', '，', text)
        
        # Remove excessive punctuation
        text = re.sub(r'[！!]{2,}', '！', text)
        text = re.sub(r'[？?]{2,}', '？', text)
        
        # Ensure proper spacing after punctuation
        text = re.sub(r'([，。！？])([^\s，。！？])', r'\1 \2', text)
        
        return text.strip()

    def segment_long_text(self, text: str, max_length: int = 200) -> List[str]:
        """Split long text by sentences for streaming TTS.

        Args:
            text: Input text to segment
            max_length: Maximum characters per segment

        Returns:
            List of text segments

        Examples:
            >>> preprocessor = TextPreprocessor()
            >>> segments = preprocessor.segment_long_text("第一句。第二句。第三句。")
            >>> len(segments)
            3
        """
        if len(text) <= max_length and not re.search(r'[。！？\n]', text[:-1] if text else text):
            return [text]

        # Split by sentence-ending punctuation
        sentences = re.split(r'([。！？\n])', text)
        
        # Recombine punctuation with sentences
        combined = []
        for i in range(0, len(sentences) - 1, 2):
            sentence = sentences[i]
            if i + 1 < len(sentences):
                sentence += sentences[i + 1]
            if sentence.strip():
                combined.append(sentence.strip())
        
        # Handle last element if odd number
        if len(sentences) % 2 == 1 and sentences[-1].strip():
            combined.append(sentences[-1].strip())

        segments = []

        for sentence in combined:
            if len(sentence) <= max_length:
                segments.append(sentence)
                continue

            for start in range(0, len(sentence), max_length):
                segments.append(sentence[start : start + max_length])

        logger.debug(f"Segmented text into {len(segments)} parts")
        return segments

    def preprocess(self, text: str) -> str:
        """Full preprocessing pipeline.

        Args:
            text: Raw input text

        Returns:
            Preprocessed text ready for TTS

        Examples:
            >>> preprocessor = TextPreprocessor()
            >>> preprocessor.preprocess("今天25度...很热！！")
            '今天二十五度。很热！'
        """
        if not text or not text.strip():
            return ""
        
        # Apply all preprocessing steps
        text = self.normalize_numbers(text)
        text = self.optimize_punctuation(text)
        
        return text
