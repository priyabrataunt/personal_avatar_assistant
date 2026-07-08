import base64
import subprocess
import tempfile
from pathlib import Path

from ava import config, ollama_client


def capture_screen(out_path=None) -> Path:
    out = Path(out_path) if out_path else Path(tempfile.mkstemp(suffix=".png")[1])
    subprocess.run(["screencapture", "-x", str(out)], check=True)
    return out


def ask_about_screen(question: str, chat_fn=ollama_client.chat,
                     capture_fn=capture_screen) -> str:
    img = capture_fn()
    b64 = base64.b64encode(Path(img).read_bytes()).decode()
    msg = ollama_client.image_message(question, b64)
    return chat_fn([msg], model=config.VISION_MODEL)
