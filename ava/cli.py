from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from ava import bridge, config, ollama_client, vision
from ava.intents import extract_memory_suggestion, parse_intent
from ava.memory import MemoryStore
from ava.notify import ReminderScheduler
from ava.persona import build_system_prompt, load_persona

MAX_HISTORY = 20


def _default_confirm(prompt: str) -> bool:
    return input(prompt).strip().lower().startswith("y")


@dataclass
class Ctx:
    store: MemoryStore
    history: list = field(default_factory=list)
    chat_fn: Callable = ollama_client.chat
    vision_fn: Callable = vision.ask_about_screen
    now_fn: Callable = datetime.now
    confirm_fn: Callable = _default_confirm
    system_prompt: str = ""


def _refresh_system_prompt(ctx: Ctx) -> None:
    facts = [f.text for f in ctx.store.list_facts()]
    ctx.system_prompt = build_system_prompt(load_persona(), facts)


def _chat(ctx: Ctx, user_text: str) -> str:
    ctx.history.append({"role": "user", "content": user_text})
    ctx.history[:] = ctx.history[-MAX_HISTORY:]
    messages = [{"role": "system", "content": ctx.system_prompt}] + ctx.history
    reply = ctx.chat_fn(messages, model=config.CODER_MODEL)
    clean, suggestion = extract_memory_suggestion(reply)
    ctx.history.append({"role": "assistant", "content": clean})
    if suggestion and ctx.confirm_fn(f'Save to memory? "{suggestion}" [y/N] '):
        ctx.store.add_fact(suggestion)
        ctx.store.export_markdown(ctx.store.db_path.parent / "memory.md")
        _refresh_system_prompt(ctx)
    return clean


def _handle_command(line: str, ctx: Ctx) -> str:
    cmd, _, arg = line.partition(" ")
    arg = arg.strip()
    if cmd == "/memory":
        facts = ctx.store.list_facts()
        return "\n".join(f"[{f.id}] {f.text}" for f in facts) or "(empty)"
    if cmd == "/remember":
        ctx.store.add_fact(arg)
        ctx.store.export_markdown(ctx.store.db_path.parent / "memory.md")
        _refresh_system_prompt(ctx)
        return f"Saved: {arg}"
    if cmd == "/forget":
        ok = ctx.store.delete_fact(int(arg))
        ctx.store.export_markdown(ctx.store.db_path.parent / "memory.md")
        _refresh_system_prompt(ctx)
        return "Forgotten." if ok else "No such fact."
    if cmd == "/import":
        md = ctx.store.db_path.parent / "memory.md"
        if not md.exists():
            return "No memory.md to import."
        n = ctx.store.import_markdown(md)
        _refresh_system_prompt(ctx)
        return f"Imported {n} memory bullets from {md.name}."
    if cmd == "/notes":
        return "\n".join(f"- {n.text}" for n in ctx.store.list_notes()) or "(no notes)"
    if cmd == "/reminders":
        return "\n".join(
            f"- {r.text} @ {r.due_at:%Y-%m-%d %H:%M}" for r in ctx.store.list_reminders()
        ) or "(no reminders)"
    if cmd == "/look":
        return ctx.vision_fn(arg or "Describe what's on my screen.")
    if cmd == "/review":
        parts = arg.split(maxsplit=1)
        path = parts[0] if parts and ("/" in parts[0] or "." in parts[0]) else None
        question = parts[1] if path and len(parts) > 1 else (arg if not path else "")
        code, label = bridge.get_code(path)
        msgs = [{"role": "system", "content": ctx.system_prompt}]
        msgs += bridge.build_review_messages(code, filename=label, question=question)
        return ctx.chat_fn(msgs, model=config.CODER_MODEL)
    if cmd in ("/quit", "/exit"):
        raise SystemExit(0)
    return f"Unknown command: {cmd}"


def handle_line(line: str, ctx: Ctx) -> str:
    line = line.strip()
    if not line:
        return ""
    if line.startswith("/"):
        return _handle_command(line, ctx)
    intent = parse_intent(line, ctx.now_fn())
    if intent:
        if intent.kind == "note":
            ctx.store.add_note(intent.text)
            return f"Noted: {intent.text}"
        if intent.kind == "reminder":
            ctx.store.add_reminder(intent.text, intent.due_at)
            return f"Reminder set: {intent.text} @ {intent.due_at:%H:%M}"
        if intent.kind == "screen":
            return ctx.vision_fn(line)
    return _chat(ctx, line)


def main() -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    store = MemoryStore(config.DB_PATH)
    ctx = Ctx(store=store)
    _refresh_system_prompt(ctx)
    scheduler = ReminderScheduler(store)
    scheduler.start()
    print("Ava is here. /memory /remember /forget /import /notes /reminders /look /review /quit")
    while True:
        try:
            line = input("you> ")
        except (EOFError, KeyboardInterrupt):
            break
        out = handle_line(line, ctx)
        if out:
            print(f"ava> {out}")
    scheduler.stop()


if __name__ == "__main__":
    main()
