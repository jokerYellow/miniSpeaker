"""LLM client for DeepSeek API.

Provides chat completion with retry logic and error handling.
"""

import time
from typing import List, Optional
from datetime import datetime
from openai import OpenAI, APIError, RateLimitError, APITimeoutError

from lib.exceptions import LLMError, TimeoutError
from lib.data_models import Message
from lib.logger import get_logger

logger = get_logger(__name__)


class DeepSeekClient:
    """LLM client for DeepSeek API (OpenAI-compatible)."""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout: int = 60,
        max_retries: int = 3,
    ):
        """Initialize DeepSeek client.

        Args:
            api_key: API key
            base_url: API base URL
            model: Model name
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts

        Raises:
            ValueError: If parameters are invalid
        """
        if not api_key:
            raise ValueError("api_key is required")

        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries

        # Initialize OpenAI client with DeepSeek endpoint
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
        )

        logger.info(f"DeepSeek client initialized: {model}")

    def chat(
        self,
        messages: List[Message],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        stream: bool = False,
    ) -> dict:
        """Send chat completion request.

        Args:
            messages: List of conversation messages
            temperature: Sampling temperature (0.0-2.0)
            max_tokens: Maximum tokens to generate
            stream: Whether to use streaming response

        Returns:
            Dict with response content, model, tokens, latency
            If stream=True, returns generator that yields chunks

        Raises:
            LLMError: If API call fails after retries
            TimeoutError: If request times out
        """
        if not messages:
            raise ValueError("messages cannot be empty")

        # Convert Message objects to dicts
        message_dicts = [msg.to_dict() for msg in messages]

        if stream:
            return self._chat_stream(message_dicts, temperature, max_tokens)
        
        start_time = time.time()
        last_error = None

        for attempt in range(1, self.max_retries + 1):
            try:
                logger.info(f"Sending chat request (attempt {attempt}/{self.max_retries})")

                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=message_dicts,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )

                latency_ms = int((time.time() - start_time) * 1000)

                result = {
                    "content": response.choices[0].message.content,
                    "model": response.model,
                    "finish_reason": response.choices[0].finish_reason,
                    "input_tokens": response.usage.prompt_tokens,
                    "output_tokens": response.usage.completion_tokens,
                    "latency_ms": latency_ms,
                }

                logger.info(
                    f"Chat response received: {result['output_tokens']} tokens, "
                    f"{latency_ms}ms"
                )

                return result

            except APITimeoutError as e:
                last_error = e
                logger.warning(f"Request timeout (attempt {attempt}): {e}")
                if attempt == self.max_retries:
                    raise TimeoutError(f"Request timeout after {self.max_retries} attempts")
                time.sleep(2 ** attempt)  # Exponential backoff

            except RateLimitError as e:
                last_error = e
                logger.warning(f"Rate limit hit (attempt {attempt}): {e}")
                if attempt == self.max_retries:
                    raise LLMError(f"Rate limit exceeded: {e}")
                time.sleep(5 * attempt)  # Longer wait for rate limits

            except APIError as e:
                last_error = e
                logger.error(f"API error (attempt {attempt}): {e}")
                if attempt == self.max_retries:
                    raise LLMError(f"API error: {e}")
                time.sleep(2 ** attempt)

            except Exception as e:
                last_error = e
                logger.error(f"Unexpected error: {e}")
                raise LLMError(f"Chat request failed: {e}")

        # Should not reach here, but just in case
        raise LLMError(f"Chat request failed after {self.max_retries} attempts: {last_error}")

    def _chat_stream(self, message_dicts, temperature, max_tokens):
        """Stream chat completion response.
        
        Yields:
            Dict with chunk content and metadata
        """
        try:
            logger.info("Sending streaming chat request")
            start_time = time.time()
            
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=message_dicts,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            
            full_content = ""
            first_chunk = True
            
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    full_content += content
                    
                    yield {
                        "content": content,
                        "full_content": full_content,
                        "is_first": first_chunk,
                        "is_final": False,
                        "latency_ms": int((time.time() - start_time) * 1000),
                    }
                    
                    first_chunk = False
            
            # Final chunk with complete info
            latency_ms = int((time.time() - start_time) * 1000)
            yield {
                "content": "",
                "full_content": full_content,
                "is_first": False,
                "is_final": True,
                "latency_ms": latency_ms,
                "output_tokens": len(full_content) // 2,  # Rough estimate
            }
            
            logger.info(f"Streaming complete: {len(full_content)} chars, {latency_ms}ms")
            
        except Exception as e:
            logger.error(f"Streaming error: {e}")
            raise LLMError(f"Streaming failed: {e}")

    def test_connection(self) -> bool:
        """Test API connection.

        Returns:
            True if connection successful, False otherwise
        """
        try:
            test_message = Message(role="user", content="测试")
            self.chat([test_message], max_tokens=5)
            logger.info("Connection test successful")
            return True
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False

    def count_tokens(self, text: str) -> int:
        """Estimate token count for text.

        Args:
            text: Input text

        Returns:
            Estimated token count (rough approximation)
        """
        # Rough estimation: ~1.5 tokens per word for English, ~2 per character for Chinese
        chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        other_chars = len(text) - chinese_chars
        
        # Rough estimate: Chinese ~2 tokens/char, English ~0.25 tokens/char
        estimated = int(chinese_chars * 2 + other_chars * 0.25)
        return max(1, estimated)

    def get_model_info(self) -> dict:
        """Get model information.

        Returns:
            Dict with model name and context length
        """
        return {
            "name": self.model,
            "context_length": 64000,  # DeepSeek-V3 context length
            "provider": "DeepSeek",
        }

    def close(self) -> None:
        """Close client and release resources."""
        logger.info("DeepSeek client closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
