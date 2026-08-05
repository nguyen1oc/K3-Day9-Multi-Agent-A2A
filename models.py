import os
import json
import urllib.request
import urllib.error

# Global Model Configuration (Required by benchmark rule 4 & 8: Model name explicitly declared in source code)
MODEL_NAME = "llama-3.1-8b-instant"
PARAMETER_SIZE = "8B"
PROVIDER = "Groq"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

def load_env_file():
    """Tự động đọc file .env ở root repo nếu chưa có biến môi trường GROQ_API_KEY"""
    if "GROQ_API_KEY" in os.environ and os.environ["GROQ_API_KEY"].strip():
        return
    
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ[k.strip()] = v.strip().strip('"').strip("'")

# Trigger loading .env
load_env_file()

def get_api_key():
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "GROQ_API_KEY chưa được thiết lập. Vui lòng tạo file .env tại thư mục gốc repo "
            "với nội dung GROQ_API_KEY=gsk_..."
        )
    return api_key

def call_llm(system_prompt: str, user_prompt: str, temperature: float = 0.0, json_mode: bool = True) -> str:
    """
    Hàm gọi LLM Llama 3.1 8B qua Groq API.
    Trả về nội dung response (str hoặc JSON string).
    """
    api_key = get_api_key()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]

    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "temperature": temperature
    }

    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(GROQ_API_URL, data=data, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp_body = resp.read().decode("utf-8")
            result_json = json.loads(resp_body)
            content = result_json["choices"][0]["message"]["content"]
            return content
    except urllib.error.HTTPError as e:
        error_resp = e.read().decode("utf-8")
        raise RuntimeError(f"Groq API HTTP Error {e.code}: {error_resp}") from e
    except Exception as e:
        raise RuntimeError(f"Lỗi khi gọi Groq API: {str(e)}") from e

if __name__ == "__main__":
    import sys
    # Support utf-8 stdout encoding on Windows
    if sys.stdout.encoding.lower() != 'utf-8':
        sys.stdout.reconfigure(encoding='utf-8')

    print(f"Testing model: {MODEL_NAME} ({PARAMETER_SIZE}) via {PROVIDER}...")
    try:
        key = get_api_key()
        print(f"Found GROQ_API_KEY (length: {len(key)})")
        res = call_llm(
            system_prompt="You are a helpful assistant that responds in JSON.",
            user_prompt="Say hello and confirm you are ready.",
            json_mode=True
        )
        print("Groq API Response Test:")
        print(res)
    except Exception as err:
        print(f"Test failed: {err}")

