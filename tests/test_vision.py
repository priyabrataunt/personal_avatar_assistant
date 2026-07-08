import base64

from ava import vision
from ava.config import VISION_MODEL


def test_ask_about_screen_routes_to_vision_model(tmp_path):
    img = tmp_path / "s.png"
    img.write_bytes(b"PNGDATA")
    seen = {}

    def fake_chat(messages, model, **kw):
        seen["model"], seen["messages"] = model, messages
        return "I see a code editor"

    out = vision.ask_about_screen(
        "what's on screen?", chat_fn=fake_chat, capture_fn=lambda: img
    )
    assert out == "I see a code editor"
    assert seen["model"] == VISION_MODEL
    b64 = base64.b64encode(b"PNGDATA").decode()
    assert b64 in str(seen["messages"])
