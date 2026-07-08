import httpx

from ava import ollama_client


class FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": "hi there"}}]}


def test_chat_posts_openai_format(monkeypatch):
    captured = {}

    def fake_post(url, json=None, timeout=None):
        captured["url"], captured["json"] = url, json
        return FakeResponse()

    monkeypatch.setattr(httpx, "post", fake_post)
    out = ollama_client.chat([{"role": "user", "content": "hello"}], model="m1")
    assert out == "hi there"
    assert captured["url"].endswith("/v1/chat/completions")
    assert captured["json"]["model"] == "m1"
    assert captured["json"]["messages"][0]["content"] == "hello"


def test_image_message_shape():
    msg = ollama_client.image_message("what is this?", "QUJD")
    part_types = {p["type"] for p in msg["content"]}
    assert msg["role"] == "user" and part_types == {"text", "image_url"}
    url = [p for p in msg["content"] if p["type"] == "image_url"][0]["image_url"]["url"]
    assert url.startswith("data:image/png;base64,QUJD")
