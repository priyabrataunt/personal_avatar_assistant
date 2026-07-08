import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

from ava import config
from ava.memory import MemoryStore
from ava.persona import build_system_prompt, load_persona

app = FastAPI(title="Ava memory proxy")


def _has_image(messages) -> bool:
    for m in messages:
        content = m.get("content")
        if isinstance(content, list):
            if any(p.get("type") == "image_url" for p in content):
                return True
    return False


def prepare_upstream_request(body: dict, facts: list[str]) -> dict:
    body = dict(body)
    messages = [m for m in body.get("messages", []) if m.get("role") != "system"]
    # Keep the caller's system content (OLV appends Live2D expression-keyword
    # instructions there) and lead with Ava's persona + memory.
    existing = "\n\n".join(
        m.get("content", "")
        for m in body.get("messages", [])
        if m.get("role") == "system" and isinstance(m.get("content"), str)
    )
    content = build_system_prompt(load_persona(), facts)
    if existing:
        content = f"{content}\n\n{existing}"
    body["messages"] = [{"role": "system", "content": content}] + messages
    body["model"] = config.VISION_MODEL if _has_image(messages) else config.CODER_MODEL
    return body


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    body = await request.json()
    store = MemoryStore(config.DB_PATH)
    facts = [f.text for f in store.list_facts()]
    upstream_body = prepare_upstream_request(body, facts)
    url = f"{config.OLLAMA_URL}/v1/chat/completions"
    if upstream_body.get("stream"):
        async def gen():
            async with httpx.AsyncClient(timeout=300.0) as client:
                async with client.stream("POST", url, json=upstream_body) as r:
                    async for chunk in r.aiter_bytes():
                        yield chunk
        return StreamingResponse(gen(), media_type="text/event-stream")
    async with httpx.AsyncClient(timeout=300.0) as client:
        r = await client.post(url, json=upstream_body)
    return JSONResponse(r.json(), status_code=r.status_code)
