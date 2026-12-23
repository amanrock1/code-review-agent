
import httpx

OLLAMA_URL = "http://localhost:11434/api/chat"


def ask_ollama(prompt: str, model: str = "gemma3:1b") -> str:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0},
    }
    response = httpx.post(OLLAMA_URL, json=payload, timeout=120)
    response.raise_for_status()
    return response.json()["message"]["content"]
