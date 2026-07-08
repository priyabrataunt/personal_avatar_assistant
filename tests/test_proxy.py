from ava.config import CODER_MODEL, VISION_MODEL
from ava.proxy import prepare_upstream_request


def test_injects_system_and_default_model():
    body = {"messages": [{"role": "user", "content": "hi"}]}
    out = prepare_upstream_request(body, ["Prefers Python"])
    assert out["model"] == CODER_MODEL
    assert out["messages"][0]["role"] == "system"
    assert "Prefers Python" in out["messages"][0]["content"]


def test_merges_existing_system_message():
    body = {
        "messages": [
            {"role": "system", "content": "olv expression keywords"},
            {"role": "user", "content": "hi"},
        ]
    }
    out = prepare_upstream_request(body, [])
    systems = [m for m in out["messages"] if m["role"] == "system"]
    assert len(systems) == 1
    assert "olv expression keywords" in systems[0]["content"]
    assert "Ava" in systems[0]["content"]


def test_image_routes_to_vision_model():
    body = {
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "what is this"},
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA"}},
                ],
            }
        ]
    }
    assert prepare_upstream_request(body, [])["model"] == VISION_MODEL
