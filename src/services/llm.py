import os
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv

load_dotenv()

def get_llm() -> ChatOpenAI:
    """
    Returns an instance of ChatOpenAI configured for OpenRouter using
    the model specified in the architecture (nvidia/nemotron-nano-9b-v2:free).
    """
    # Prefer OpenRouter as per architecture.md
    api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
    base_url = "https://openrouter.ai/api/v1" if os.getenv("OPENROUTER_API_KEY") else os.getenv("OPENAI_BASE_URL")

    if not api_key:
        raise ValueError("Missing OPENROUTER_API_KEY or OPENAI_API_KEY in .env file.")

    return ChatOpenAI(
        model="openai/gpt-4o-mini",
        temperature=0.0,
        api_key=api_key,
        base_url=base_url
    )
