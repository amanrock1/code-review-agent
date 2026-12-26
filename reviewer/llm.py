import httpx

OLLAMA_URL = "http://localhost:11434/api/chat"


def ask_ollama(
    prompt: str,
    model: str = "gemma3:1b",
    system: str | None = None,
    schema: dict | None = None,
) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": 0},
    }
    if schema:
        payload["format"] = schema

    try:
        response = httpx.post(OLLAMA_URL, json=payload, timeout=120)
    except httpx.ConnectError:
        raise RuntimeError("Cannot reach Ollama at " + OLLAMA_URL + ". Is it running?") from None
    response.raise_for_status()
    return response.json()["message"]["content"]
