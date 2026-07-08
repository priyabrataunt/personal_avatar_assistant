from ava.bridge import build_review_messages, get_code


def test_get_code_from_file(tmp_path):
    f = tmp_path / "x.py"
    f.write_text("print(1)")
    code, label = get_code(str(f))
    assert code == "print(1)" and label == "x.py"


def test_get_code_from_clipboard(monkeypatch):
    monkeypatch.setattr("ava.bridge.read_clipboard", lambda: "pasted code")
    code, label = get_code(None)
    assert code == "pasted code" and label == "clipboard"


def test_build_review_messages():
    msgs = build_review_messages("def f(): pass", filename="a.py", question="any bugs?")
    assert msgs[0]["role"] == "user"
    text = msgs[0]["content"]
    assert "def f(): pass" in text and "a.py" in text and "any bugs?" in text
    assert "teach" in text.lower()
