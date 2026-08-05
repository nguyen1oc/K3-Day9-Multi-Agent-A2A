import os
import requests
from dotenv import load_dotenv

load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL_ID = "qwen/qwen3.5-9b"


def call_qwen(prompt: str, system_prompt: str = "You are a helpful assistant.") -> str:
    """
    Calls qwen/qwen-2.5-7b-instruct via OpenRouter API.
    OPENROUTER_API_KEY must be set in your .env file.
    """
    if not OPENROUTER_API_KEY:
        raise ValueError("OPENROUTER_API_KEY is not set in environment or .env file.")

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/nguyen1oc/K3-Day9-Multi-Agent-A2A",
        "X-Title": "Multi-Agent Dispute Resolution",
    }

    payload = {
        "model": MODEL_ID,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.0,
    }

    import time
    max_retries = 3
    backoff_factor = 2
    for attempt in range(max_retries):
        try:
            response = requests.post(OPENROUTER_BASE_URL, headers=headers, json=payload, timeout=45)
            response.raise_for_status()
            result = response.json()
            if "choices" in result and len(result["choices"]) > 0:
                return result["choices"][0]["message"]["content"]
            raise KeyError(f"Unexpected response structure: {result}")
        except (requests.exceptions.RequestException, KeyError, Exception) as e:
            if attempt == max_retries - 1:
                raise e
            sleep_time = backoff_factor ** attempt
            print(f"\n[API Warning] Attempt {attempt+1}/{max_retries} failed: {e}. Retrying in {sleep_time}s...", flush=True)
            time.sleep(sleep_time)


if __name__ == "__main__":
    print(f"Testing OpenRouter with model: {MODEL_ID}")
    try:
        res = call_qwen("Say 'success' in exactly one word.")
        print(f"Response: {res}")
    except Exception as e:
        print(f"Test failed: {e}")
        print("Hint: Create a '.env' file with 'OPENROUTER_API_KEY=your_key_here'")
