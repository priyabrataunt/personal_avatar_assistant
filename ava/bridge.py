import subprocess
from pathlib import Path


def read_clipboard() -> str:
    return subprocess.run(["pbpaste"], capture_output=True, text=True).stdout


def get_code(path: str | None) -> tuple[str, str]:
    if path:
        p = Path(path).expanduser()
        return p.read_text(), p.name
    return read_clipboard(), "clipboard"


def build_review_messages(code: str, filename: str = "", question: str = "") -> list[dict]:
    q = question or "Review this code as my coding trainer."
    text = (
        f"{q}\n\n"
        f"Here is the actual text of my code ({filename or 'snippet'}):\n"
        f"```\n{code}\n```\n\n"
        "Remember: teach me. Point out bugs and the why, ask me a guiding "
        "question, and suggest fixes I should type myself. Don't rewrite the "
        "whole file unless I explicitly ask."
    )
    return [{"role": "user", "content": text}]
