import httpx

from ava import config


def chat(messages, model, base_url=config.OLLAMA_URL, timeout=180.0) -> str:
    resp = httpx.post(
        f"{base_url}/v1/chat/completions",
        json={"model": model, "messages": messages},
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def image_message(question: str, image_b64: str) -> dict:
    return {
        "role": "user",
        "content": [
            {"type": "text", "text": question},
            {"type": "image_url",
             "image_url": {"url": f"data:image/png;base64,{image_b64}"}},
        ],
    }
