from datetime import datetime

from ava.cli import Ctx, handle_line
from ava.memory import MemoryStore


def make_ctx(tmp_path, chat_reply="ok", confirm=False):
    store = MemoryStore(tmp_path / "t.db")
    return Ctx(
        store=store,
        history=[],
        chat_fn=lambda messages, model, **kw: chat_reply,
        vision_fn=lambda q, **kw: "screen looks fine",
        now_fn=lambda: datetime(2026, 7, 7, 14, 0),
        confirm_fn=lambda prompt: confirm,
        system_prompt="sys",
    )


def test_remember_and_memory(tmp_path):
    ctx = make_ctx(tmp_path)
    handle_line("/remember Prefers Python", ctx)
    assert "Prefers Python" in handle_line("/memory", ctx)


def test_forget(tmp_path):
    ctx = make_ctx(tmp_path)
    handle_line("/remember temp", ctx)
    fid = ctx.store.list_facts()[0].id
    handle_line(f"/forget {fid}", ctx)
    assert ctx.store.list_facts() == []


def test_note_intent_routed(tmp_path):
    ctx = make_ctx(tmp_path)
    out = handle_line("make a note: buy milk", ctx)
    assert "note" in out.lower()
    assert ctx.store.list_notes()[0].text == "buy milk"


def test_reminder_intent_routed(tmp_path):
    ctx = make_ctx(tmp_path)
    handle_line("remind me to stretch in 5 minutes", ctx)
    assert ctx.store.list_reminders()[0].text == "stretch"


def test_chat_with_memory_suggestion_approved(tmp_path):
    ctx = make_ctx(
        tmp_path, chat_reply="Cool!\nMEMORY_SUGGESTION: Likes Rust", confirm=True
    )
    out = handle_line("i've been enjoying rust lately", ctx)
    assert "Cool!" in out and "MEMORY_SUGGESTION" not in out
    assert [f.text for f in ctx.store.list_facts()] == ["Likes Rust"]


def test_import_memory_md(tmp_path):
    ctx = make_ctx(tmp_path)
    (tmp_path / "memory.md").write_text("# Ava's Memory\n\n- Loves tests\n")
    out = handle_line("/import", ctx)
    assert "1" in out
    assert [f.text for f in ctx.store.list_facts()] == ["Loves tests"]


def test_screen_intent_calls_vision(tmp_path):
    ctx = make_ctx(tmp_path)
    assert "screen looks fine" in handle_line("look at my screen please", ctx)
