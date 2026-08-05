import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

from config import MODEL_NAME

load_dotenv()


def get_llm() -> ChatOpenAI:
    """
    Returns an instance of ChatOpenAI configured for OpenRouter using
    the model specified in config.py (nvidia/nemotron-nano-9b-v2:free).
    """
    api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
    base_url = (
        "https://openrouter.ai/api/v1"
        if os.getenv("OPENROUTER_API_KEY")
        else os.getenv("OPENAI_BASE_URL")
    )

    if not api_key:
        raise ValueError("Missing OPENROUTER_API_KEY or OPENAI_API_KEY in .env file.")

    return ChatOpenAI(
        model=MODEL_NAME, temperature=0.0, api_key=api_key, base_url=base_url
    )
