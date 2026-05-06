from pathlib import Path
import sys

import pytest
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from src.services.llm_client import DeepSeekClient


def test_test_connection_returns_true_when_chat_succeeds():
    env_path = Path(__file__).resolve().parents[2] / "config" / ".env.macbook"
    load_dotenv(env_path, override=True)

    api_key = env_path and __import__("os").getenv("DEEPSEEK_API_KEY")
    base_url = __import__("os").getenv("DEEPSEEK_BASE_URL")
    model = __import__("os").getenv("DEEPSEEK_MODEL")

    if not api_key or not base_url or not model:
        pytest.skip("config/.env.macbook is missing DeepSeek configuration")

    client = DeepSeekClient(
        api_key=api_key,
        base_url=base_url,
        model=model,
    )

    assert client.test_connection() is True
