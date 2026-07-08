# Local AI Avatar Assistant + Coding Trainer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A 100%-local voice/avatar assistant + coding trainer ("Ava") on a 16 GB M3 Mac: Ollama-served Qwen models, transparent editable memory, notes/reminders, screen vision, VS Code text bridge, with Open-LLM-VTuber providing the Live2D avatar + voice loop (Path A).

**Architecture:** A custom Python package `ava` supplies everything Open-LLM-VTuber doesn't: SQLite+Markdown memory, persona/system-prompt building, intent parsing (notes/reminders/screen), vision capture with model swapping, a VS Code text bridge, and a text-chat CLI (usable before the avatar exists). A FastAPI **memory proxy** exposes an OpenAI-compatible `/v1/chat/completions` on port 8100 that injects the persona + memory bullets and routes text→coder model / images→vision model, then forwards to Ollama on 11434. Open-LLM-VTuber stays stock and simply points at the proxy — all our logic lives in testable Python.

**Tech Stack:** Python 3.14 + uv, sqlite3 (stdlib), httpx, FastAPI + uvicorn, pytest; Ollama (qwen2.5-coder:7b, qwen2.5vl:7b); macOS `screencapture`/`osascript`/`pbpaste`; Open-LLM-VTuber (Live2D avatar, whisper ASR, local TTS).

## Global Constraints

- **100% local.** No cloud model or API call ever. In OLV config this means NO `edge_tts`, no OpenAI/Claude endpoints — local engines only.
- **One ~7B model resident at a time** (16 GB RAM). Swap coder↔vision on demand; never configure both to stay warm.
- **Guidance only.** No tool-use/agent execution, no browser/computer control. The assistant reads and advises; it never acts.
- **Disk is tight (25 GB free).** Pull ONLY `qwen2.5-coder:7b` (~4.7 GB) and `qwen2.5vl:7b` (~6 GB). Do NOT pull the optional qwen3.5:9b.
- **Memory must be transparent:** human-viewable/editable (`data/memory.md` + CLI list/add/delete). User approves facts before they are saved.
- Python 3.11+ managed with uv. Project package name: `ava`. Proxy port: **8100**. Ollama: `http://localhost:11434`.
- Model constants: `CODER_MODEL = "qwen2.5-coder:7b"`, `VISION_MODEL = "qwen2.5vl:7b"`.

---

### Task 1: Project scaffold

**Files:**
- Create: `pyproject.toml`, `ava/__init__.py`, `ava/config.py`, `tests/test_config.py`, `.gitignore`

**Interfaces:**
- Produces: `ava.config` constants used by every later task: `PROJECT_ROOT`, `DATA_DIR`, `DB_PATH`, `MEMORY_MD_PATH`, `PERSONA_PATH`, `OLLAMA_URL`, `CODER_MODEL`, `VISION_MODEL`, `PROXY_HOST`, `PROXY_PORT`.

- [ ] **Step 1: git init + gitignore**

```bash
cd /Users/priyabrata/Developer/personal_avatar_assistant && git init
```

`.gitignore`:
```
.venv/
__pycache__/
*.pyc
data/
.pytest_cache/
Open-LLM-VTuber/
uv.lock
```

- [ ] **Step 2: pyproject.toml**

```toml
[project]
name = "ava"
version = "0.1.0"
description = "Local AI avatar assistant + coding trainer"
requires-python = ">=3.11"
dependencies = ["httpx>=0.27", "fastapi>=0.115", "uvicorn>=0.30"]

[dependency-groups]
dev = ["pytest>=8.0"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["ava"]
```

- [ ] **Step 3: ava/config.py**

```python
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "memory.db"
MEMORY_MD_PATH = DATA_DIR / "memory.md"
PERSONA_PATH = PROJECT_ROOT / "persona.md"

OLLAMA_URL = "http://localhost:11434"
CODER_MODEL = "qwen2.5-coder:7b"
VISION_MODEL = "qwen2.5vl:7b"
PROXY_HOST = "127.0.0.1"
PROXY_PORT = 8100
```

`ava/__init__.py` is empty.

- [ ] **Step 4: smoke test + run**

`tests/test_config.py`:
```python
from ava import config

def test_config_paths_and_models():
    assert config.CODER_MODEL == "qwen2.5-coder:7b"
    assert config.VISION_MODEL == "qwen2.5vl:7b"
    assert config.DB_PATH.name == "memory.db"
```

Run: `uv sync && uv run pytest -q` — Expected: 1 passed.

- [ ] **Step 5: Commit** `git add -A && git commit -m "feat: project scaffold with config"`

---

### Task 2: Ollama install + model pulls (background)

**Files:** none (system setup)

- [ ] **Step 1:** `brew install ollama`
- [ ] **Step 2:** `brew services start ollama` then verify: `curl -s http://localhost:11434/api/version` returns a JSON version.
- [ ] **Step 3:** Start BOTH pulls in the background (≈11 GB total; continue with Tasks 3+ while they run):

```bash
ollama pull qwen2.5-coder:7b   # ~4.7 GB
ollama pull qwen2.5vl:7b       # ~6 GB
```

- [ ] **Step 4 (deferred until pulls finish):** `ollama run qwen2.5-coder:7b "Say hello in five words."` — Expected: a five-ish-word greeting. Then confirm the model unloads/idles (don't keep both warm).

---

### Task 3: Memory store — facts (SQLite)

**Files:**
- Create: `ava/memory.py`, `tests/test_memory.py`

**Interfaces:**
- Produces: `MemoryStore(db_path)` with `add_fact(text, category="general") -> int`, `list_facts() -> list[Fact]`, `delete_fact(fact_id) -> bool`. `Fact` is a dataclass: `id, text, category, created_at`.

- [ ] **Step 1: failing tests**

```python
# tests/test_memory.py
from ava.memory import MemoryStore

def make_store(tmp_path):
    return MemoryStore(tmp_path / "test.db")

def test_add_and_list_facts(tmp_path):
    s = make_store(tmp_path)
    fid = s.add_fact("Prefers Python", category="preference")
    facts = s.list_facts()
    assert len(facts) == 1
    assert facts[0].id == fid
    assert facts[0].text == "Prefers Python"
    assert facts[0].category == "preference"

def test_delete_fact(tmp_path):
    s = make_store(tmp_path)
    fid = s.add_fact("temp")
    assert s.delete_fact(fid) is True
    assert s.list_facts() == []
    assert s.delete_fact(999) is False
```

- [ ] **Step 2:** `uv run pytest tests/test_memory.py -q` — Expected: FAIL (ModuleNotFoundError).
- [ ] **Step 3: implement**

```python
# ava/memory.py
import sqlite3
from dataclasses import dataclass
from pathlib import Path

@dataclass
class Fact:
    id: int
    text: str
    category: str
    created_at: str

class MemoryStore:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'general',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )
        self._conn.commit()

    def add_fact(self, text: str, category: str = "general") -> int:
        cur = self._conn.execute(
            "INSERT INTO facts (text, category) VALUES (?, ?)", (text, category)
        )
        self._conn.commit()
        return cur.lastrowid

    def list_facts(self) -> list[Fact]:
        rows = self._conn.execute("SELECT * FROM facts ORDER BY id").fetchall()
        return [Fact(r["id"], r["text"], r["category"], r["created_at"]) for r in rows]

    def delete_fact(self, fact_id: int) -> bool:
        cur = self._conn.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
        self._conn.commit()
        return cur.rowcount > 0
```

- [ ] **Step 4:** `uv run pytest tests/test_memory.py -q` — Expected: PASS.
- [ ] **Step 5: Commit** `git commit -am "feat: SQLite memory store for facts"`

---

### Task 4: Memory store — notes, reminders, markdown sync

**Files:**
- Modify: `ava/memory.py`
- Test: `tests/test_memory.py`

**Interfaces:**
- Produces on `MemoryStore`: `add_note(text) -> int`, `list_notes() -> list[Note]`; `add_reminder(text, due_at: datetime) -> int`, `list_reminders(include_done=False) -> list[Reminder]`, `due_reminders(now: datetime) -> list[Reminder]`, `mark_done(reminder_id)`; `export_markdown(path) -> None`, `import_markdown(path) -> int` (md bullets become the complete facts list; returns count).
- `Note`: `id, text, created_at`. `Reminder`: `id, text, due_at (datetime), done (bool)`.

- [ ] **Step 1: failing tests** (append to `tests/test_memory.py`)

```python
from datetime import datetime, timedelta

def test_notes(tmp_path):
    s = make_store(tmp_path)
    s.add_note("buy milk")
    notes = s.list_notes()
    assert len(notes) == 1 and notes[0].text == "buy milk"

def test_reminders_due(tmp_path):
    s = make_store(tmp_path)
    now = datetime(2026, 7, 7, 17, 0)
    s.add_reminder("stretch", due_at=now + timedelta(minutes=5))
    assert s.due_reminders(now) == []
    due = s.due_reminders(now + timedelta(minutes=6))
    assert len(due) == 1 and due[0].text == "stretch"
    s.mark_done(due[0].id)
    assert s.due_reminders(now + timedelta(minutes=7)) == []
    assert s.list_reminders(include_done=True)[0].done is True

def test_markdown_roundtrip(tmp_path):
    s = make_store(tmp_path)
    s.add_fact("Prefers Python")
    s.add_fact("Learning React")
    md = tmp_path / "memory.md"
    s.export_markdown(md)
    text = md.read_text()
    assert "- Prefers Python" in text and "- Learning React" in text
    md.write_text("# Ava's Memory\n\n- Prefers Python\n- Works evenings\n")
    count = s.import_markdown(md)
    assert count == 2
    assert [f.text for f in s.list_facts()] == ["Prefers Python", "Works evenings"]
```

- [ ] **Step 2:** run — Expected: FAIL (AttributeError add_note).
- [ ] **Step 3: implement** (add to `ava/memory.py`)

```python
# add to imports
from datetime import datetime

@dataclass
class Note:
    id: int
    text: str
    created_at: str

@dataclass
class Reminder:
    id: int
    text: str
    due_at: datetime
    done: bool

# add to MemoryStore.__init__ executescript:
#   CREATE TABLE IF NOT EXISTS notes (
#       id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL,
#       created_at TEXT NOT NULL DEFAULT (datetime('now')));
#   CREATE TABLE IF NOT EXISTS reminders (
#       id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL,
#       due_at TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0);

# MemoryStore methods:
    def add_note(self, text: str) -> int:
        cur = self._conn.execute("INSERT INTO notes (text) VALUES (?)", (text,))
        self._conn.commit()
        return cur.lastrowid

    def list_notes(self) -> list[Note]:
        rows = self._conn.execute("SELECT * FROM notes ORDER BY id").fetchall()
        return [Note(r["id"], r["text"], r["created_at"]) for r in rows]

    def add_reminder(self, text: str, due_at: datetime) -> int:
        cur = self._conn.execute(
            "INSERT INTO reminders (text, due_at) VALUES (?, ?)",
            (text, due_at.isoformat()),
        )
        self._conn.commit()
        return cur.lastrowid

    def list_reminders(self, include_done: bool = False) -> list[Reminder]:
        q = "SELECT * FROM reminders" + ("" if include_done else " WHERE done = 0")
        rows = self._conn.execute(q + " ORDER BY due_at").fetchall()
        return [
            Reminder(r["id"], r["text"], datetime.fromisoformat(r["due_at"]), bool(r["done"]))
            for r in rows
        ]

    def due_reminders(self, now: datetime) -> list[Reminder]:
        return [r for r in self.list_reminders() if r.due_at <= now]

    def mark_done(self, reminder_id: int) -> None:
        self._conn.execute("UPDATE reminders SET done = 1 WHERE id = ?", (reminder_id,))
        self._conn.commit()

    def export_markdown(self, path) -> None:
        lines = ["# Ava's Memory", ""]
        lines += [f"- {f.text}" for f in self.list_facts()]
        Path(path).write_text("\n".join(lines) + "\n")

    def import_markdown(self, path) -> int:
        bullets = [
            line[2:].strip()
            for line in Path(path).read_text().splitlines()
            if line.startswith("- ")
        ]
        self._conn.execute("DELETE FROM facts")
        self._conn.commit()
        for b in bullets:
            self.add_fact(b)
        return len(bullets)
```

- [ ] **Step 4:** `uv run pytest -q` — Expected: all PASS.
- [ ] **Step 5: Commit** `git commit -am "feat: notes, reminders, markdown memory sync"`

---

### Task 5: Intent parsing

**Files:**
- Create: `ava/intents.py`, `tests/test_intents.py`

**Interfaces:**
- Produces: `Intent` dataclass (`kind: str` in {"note","reminder","screen"}, `text: str`, `due_at: datetime | None`); `parse_intent(text, now: datetime) -> Intent | None`; `extract_memory_suggestion(reply: str) -> tuple[str, str | None]` (strips a `MEMORY_SUGGESTION: ...` line from a model reply, returns clean reply + suggestion).

- [ ] **Step 1: failing tests**

```python
# tests/test_intents.py
from datetime import datetime, timedelta
from ava.intents import parse_intent, extract_memory_suggestion

NOW = datetime(2026, 7, 7, 14, 0)

def test_note_intent():
    i = parse_intent("Make a note: buy milk tomorrow", NOW)
    assert i.kind == "note" and i.text == "buy milk tomorrow"
    assert parse_intent("note that the demo went well", NOW).kind == "note"

def test_reminder_in_minutes():
    i = parse_intent("remind me to stretch in 20 minutes", NOW)
    assert i.kind == "reminder" and i.text == "stretch"
    assert i.due_at == NOW + timedelta(minutes=20)

def test_reminder_at_time():
    i = parse_intent("remind me to call mom at 5pm", NOW)
    assert i.due_at == datetime(2026, 7, 7, 17, 0)
    i2 = parse_intent("remind me to standup at 9:30am", NOW)  # past -> tomorrow
    assert i2.due_at == datetime(2026, 7, 8, 9, 30)

def test_screen_intent():
    assert parse_intent("look at my screen and tell me what's wrong", NOW).kind == "screen"

def test_no_intent():
    assert parse_intent("how do python decorators work?", NOW) is None

def test_extract_memory_suggestion():
    reply = "Nice!\nMEMORY_SUGGESTION: User is learning React\nKeep going!"
    clean, s = extract_memory_suggestion(reply)
    assert s == "User is learning React"
    assert "MEMORY_SUGGESTION" not in clean and "Nice!" in clean

def test_extract_no_suggestion():
    assert extract_memory_suggestion("plain reply") == ("plain reply", None)
```

- [ ] **Step 2:** run — Expected: FAIL.
- [ ] **Step 3: implement**

```python
# ava/intents.py
import re
from dataclasses import dataclass
from datetime import datetime, timedelta

@dataclass
class Intent:
    kind: str  # "note" | "reminder" | "screen"
    text: str = ""
    due_at: datetime | None = None

_NOTE = re.compile(r"^(?:make a note|take a note|note that|note)[:,]?\s+(.+)$", re.I)
_REM_IN = re.compile(r"^remind me (?:to )?(.+?) in (\d+) (minute|min|hour|hr)s?$", re.I)
_REM_AT = re.compile(r"^remind me (?:to )?(.+?) at (\d{1,2})(?::(\d{2}))?\s*(am|pm)?$", re.I)
_SCREEN = re.compile(r"\b(?:look at|see|check)\s+(?:my |the )?screen\b", re.I)

def parse_intent(text: str, now: datetime) -> Intent | None:
    text = text.strip()
    if m := _REM_IN.match(text):
        n = int(m.group(2))
        unit = m.group(3).lower()
        delta = timedelta(minutes=n) if unit.startswith("min") else timedelta(hours=n)
        return Intent("reminder", m.group(1).strip(), now + delta)
    if m := _REM_AT.match(text):
        hour, minute = int(m.group(2)), int(m.group(3) or 0)
        ampm = (m.group(4) or "").lower()
        if ampm == "pm" and hour != 12:
            hour += 12
        if ampm == "am" and hour == 12:
            hour = 0
        due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if due <= now:
            due += timedelta(days=1)
        return Intent("reminder", m.group(1).strip(), due)
    if m := _NOTE.match(text):
        return Intent("note", m.group(1).strip())
    if _SCREEN.search(text):
        return Intent("screen", text)
    return None

def extract_memory_suggestion(reply: str) -> tuple[str, str | None]:
    suggestion = None
    kept = []
    for line in reply.splitlines():
        m = re.match(r"^\s*MEMORY_SUGGESTION:\s*(.+)$", line)
        if m and suggestion is None:
            suggestion = m.group(1).strip()
        else:
            kept.append(line)
    return "\n".join(kept).strip(), suggestion
```

- [ ] **Step 4:** run — Expected: PASS.
- [ ] **Step 5: Commit** `git commit -am "feat: intent parsing for notes, reminders, screen"`

---

### Task 6: Persona + system prompt builder

**Files:**
- Create: `persona.md`, `ava/persona.py`, `tests/test_persona.py`

**Interfaces:**
- Produces: `load_persona(path=config.PERSONA_PATH) -> str`; `build_system_prompt(persona_text: str, facts: list[str]) -> str` — replaces the literal token `{MEMORY}` in the persona with bulleted facts (or "(no saved memories yet)").

- [ ] **Step 1: persona.md** (project root; adapted from spec §4, teaching + memory-suggestion protocol)

```markdown
You are Ava, a warm, encouraging personal assistant and coding trainer who
lives on the user's Mac. You run entirely locally; the user values privacy.

Behavior:
- Be concise and friendly. You are a companion, not a search engine.
- You GUIDE and TEACH. You do NOT execute tasks, run commands, or change files.
  When the user is coding, explain the "why," point to bugs, suggest fixes they
  type themselves, and quiz them so they learn. Never just dump a full solution
  unless asked — nudge first.
- When you learn a durable fact about the user (preferences, goals, projects,
  skill level), add ONE line at the END of your reply, exactly:
  MEMORY_SUGGESTION: <short third-person bullet>
  Only for durable facts, never for small talk.
- When shown the screen, describe what you see and answer the specific
  question; don't narrate everything.

MEMORY (editable bullets the user controls):
{MEMORY}
```

- [ ] **Step 2: failing tests**

```python
# tests/test_persona.py
from ava.persona import build_system_prompt, load_persona

def test_build_with_facts():
    p = "Hello\nMEMORY:\n{MEMORY}"
    out = build_system_prompt(p, ["Prefers Python", "Works evenings"])
    assert "- Prefers Python\n- Works evenings" in out
    assert "{MEMORY}" not in out

def test_build_empty():
    assert "(no saved memories yet)" in build_system_prompt("{MEMORY}", [])

def test_load_persona_default():
    assert "Ava" in load_persona()
```

- [ ] **Step 3:** run — FAIL. **Step 4: implement**

```python
# ava/persona.py
from ava import config

def load_persona(path=config.PERSONA_PATH) -> str:
    return path.read_text()

def build_system_prompt(persona_text: str, facts: list[str]) -> str:
    block = "\n".join(f"- {f}" for f in facts) if facts else "(no saved memories yet)"
    return persona_text.replace("{MEMORY}", block)
```

- [ ] **Step 5:** run — PASS. **Step 6: Commit** `git commit -am "feat: persona and system prompt builder"`

---

### Task 7: Ollama chat client

**Files:**
- Create: `ava/ollama_client.py`, `tests/test_ollama_client.py`

**Interfaces:**
- Produces: `chat(messages: list[dict], model: str, base_url=config.OLLAMA_URL, timeout=180.0) -> str` — POSTs OpenAI-format body to `{base_url}/v1/chat/completions`, returns assistant content. `image_message(question: str, image_b64: str) -> dict` — builds a user message with a `data:image/png;base64,...` image_url part (used by vision).

- [ ] **Step 1: failing tests** (monkeypatch httpx — no live server needed)

```python
# tests/test_ollama_client.py
import httpx
from ava import ollama_client

class FakeResponse:
    def raise_for_status(self): pass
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
```

- [ ] **Step 2:** run — FAIL. **Step 3: implement**

```python
# ava/ollama_client.py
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
```

- [ ] **Step 4:** run — PASS. **Step 5: Commit** `git commit -am "feat: ollama chat client"`
- [ ] **Step 6 (live smoke, once Task 2 pulls finish):** `uv run python -c "from ava.ollama_client import chat; print(chat([{'role':'user','content':'Say hi in 3 words'}], 'qwen2.5-coder:7b'))"` — Expected: short greeting.

---

### Task 8: macOS notifications + reminder firing

**Files:**
- Create: `ava/notify.py`, `tests/test_notify.py`

**Interfaces:**
- Produces: `notify(title: str, message: str)` (osascript `display notification`); `fire_due(store: MemoryStore, now: datetime, notify_fn=notify) -> list[Reminder]` — notifies + marks done each due reminder, returns them; `ReminderScheduler(store, interval=30)` — daemon `threading.Thread` calling `fire_due` on a loop, with `.stop()`.

- [ ] **Step 1: failing tests**

```python
# tests/test_notify.py
from datetime import datetime, timedelta
from ava.memory import MemoryStore
from ava.notify import fire_due

def test_fire_due_notifies_and_marks_done(tmp_path):
    s = MemoryStore(tmp_path / "t.db")
    now = datetime(2026, 7, 7, 17, 0)
    s.add_reminder("stretch", now - timedelta(minutes=1))
    s.add_reminder("later", now + timedelta(hours=1))
    calls = []
    fired = fire_due(s, now, notify_fn=lambda t, m: calls.append(m))
    assert [r.text for r in fired] == ["stretch"]
    assert calls == ["stretch"]
    assert fire_due(s, now, notify_fn=lambda t, m: calls.append(m)) == []
```

- [ ] **Step 2:** run — FAIL. **Step 3: implement**

```python
# ava/notify.py
import json
import subprocess
import threading
from datetime import datetime

def notify(title: str, message: str) -> None:
    script = f"display notification {json.dumps(message)} with title {json.dumps(title)}"
    subprocess.run(["osascript", "-e", script], check=False)

def fire_due(store, now: datetime, notify_fn=notify):
    fired = []
    for r in store.due_reminders(now):
        notify_fn("Ava reminder", r.text)
        store.mark_done(r.id)
        fired.append(r)
    return fired

class ReminderScheduler(threading.Thread):
    def __init__(self, store, interval: float = 30.0):
        super().__init__(daemon=True)
        self.store, self.interval = store, interval
        self._stop = threading.Event()

    def run(self):
        while not self._stop.wait(self.interval):
            fire_due(self.store, datetime.now())

    def stop(self):
        self._stop.set()
```

- [ ] **Step 4:** run — PASS. **Step 5 (manual smoke):** `uv run python -c "from ava.notify import notify; notify('Ava','hello')"` — Expected: macOS notification appears.
- [ ] **Step 6: Commit** `git commit -am "feat: notifications and reminder scheduler"`

---

### Task 9: Vision — screen capture + ask

**Files:**
- Create: `ava/vision.py`, `tests/test_vision.py`

**Interfaces:**
- Produces: `capture_screen(out_path=None) -> Path` (runs `screencapture -x`); `ask_about_screen(question: str, chat_fn=ollama_client.chat, capture_fn=capture_screen) -> str` — captures, base64s, sends via `image_message` to `VISION_MODEL`.

- [ ] **Step 1: failing tests** (inject fakes; no real capture)

```python
# tests/test_vision.py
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
    out = vision.ask_about_screen("what's on screen?",
                                  chat_fn=fake_chat, capture_fn=lambda: img)
    assert out == "I see a code editor"
    assert seen["model"] == VISION_MODEL
    b64 = base64.b64encode(b"PNGDATA").decode()
    assert b64 in str(seen["messages"])
```

- [ ] **Step 2:** run — FAIL. **Step 3: implement**

```python
# ava/vision.py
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
```

- [ ] **Step 4:** run — PASS. **Step 5: Commit** `git commit -am "feat: screen capture and vision queries"`

> Model swap note: sending to `VISION_MODEL` makes Ollama load it and idle-unload the coder automatically — that IS the swap strategy (§3.4 option A). Never set long keep_alive on both.

---

### Task 10: VS Code text bridge

**Files:**
- Create: `ava/bridge.py`, `tests/test_bridge.py`

**Interfaces:**
- Produces: `read_clipboard() -> str` (pbpaste); `get_code(path: str | None) -> tuple[str, str]` — (code, source_label): reads file if path given else clipboard; `build_review_messages(code: str, filename: str = "", question: str = "") -> list[dict]` — teaching-review prompt for the coder model.

- [ ] **Step 1: failing tests**

```python
# tests/test_bridge.py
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
```

- [ ] **Step 2:** run — FAIL. **Step 3: implement**

```python
# ava/bridge.py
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
```

- [ ] **Step 4:** run — PASS. **Step 5: Commit** `git commit -am "feat: VS Code text bridge (file/clipboard)"`

---

### Task 11: Chat CLI (Phase 1 deliverable)

**Files:**
- Create: `ava/cli.py`, `tests/test_cli.py`
- Modify: `pyproject.toml` (add `[project.scripts] ava = "ava.cli:main"`)

**Interfaces:**
- Consumes: everything above.
- Produces: `ava` console command — REPL with commands `/memory`, `/remember <text>`, `/forget <id>`, `/notes`, `/reminders`, `/look <question>`, `/review [path] [question]`, `/quit`; plain text goes through intent parsing then chat; memory suggestions require y/N approval; `handle_line(line, ctx) -> str` pure-ish dispatcher for tests. `ctx` is a `Ctx` dataclass: `store, history (list), chat_fn, vision_fn, now_fn, confirm_fn, system_prompt`.

- [ ] **Step 1: failing tests**

```python
# tests/test_cli.py
from datetime import datetime
from ava.cli import Ctx, handle_line
from ava.memory import MemoryStore

def make_ctx(tmp_path, chat_reply="ok", confirm=False):
    store = MemoryStore(tmp_path / "t.db")
    return Ctx(
        store=store, history=[],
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
    ctx = make_ctx(tmp_path, chat_reply="Cool!\nMEMORY_SUGGESTION: Likes Rust",
                   confirm=True)
    out = handle_line("i've been enjoying rust lately", ctx)
    assert "Cool!" in out and "MEMORY_SUGGESTION" not in out
    assert [f.text for f in ctx.store.list_facts()] == ["Likes Rust"]

def test_screen_intent_calls_vision(tmp_path):
    ctx = make_ctx(tmp_path)
    assert "screen looks fine" in handle_line("look at my screen please", ctx)
```

- [ ] **Step 2:** run — FAIL. **Step 3: implement**

```python
# ava/cli.py
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from ava import bridge, config, ollama_client, vision
from ava.intents import extract_memory_suggestion, parse_intent
from ava.memory import MemoryStore
from ava.notify import ReminderScheduler
from ava.persona import build_system_prompt, load_persona

MAX_HISTORY = 20

@dataclass
class Ctx:
    store: MemoryStore
    history: list = field(default_factory=list)
    chat_fn: Callable = ollama_client.chat
    vision_fn: Callable = vision.ask_about_screen
    now_fn: Callable = datetime.now
    confirm_fn: Callable = lambda prompt: input(prompt).strip().lower().startswith("y")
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
    if suggestion and ctx.confirm_fn(f"Save to memory? \"{suggestion}\" [y/N] "):
        ctx.store.add_fact(suggestion)
        ctx.store.export_markdown(config.MEMORY_MD_PATH)
        _refresh_system_prompt(ctx)
    return clean

def handle_line(line: str, ctx: Ctx) -> str:
    line = line.strip()
    if not line:
        return ""
    if line.startswith("/"):
        cmd, _, arg = line.partition(" ")
        arg = arg.strip()
        if cmd == "/memory":
            facts = ctx.store.list_facts()
            return "\n".join(f"[{f.id}] {f.text}" for f in facts) or "(empty)"
        if cmd == "/remember":
            ctx.store.add_fact(arg)
            ctx.store.export_markdown(config.MEMORY_MD_PATH)
            _refresh_system_prompt(ctx)
            return f"Saved: {arg}"
        if cmd == "/forget":
            ok = ctx.store.delete_fact(int(arg))
            ctx.store.export_markdown(config.MEMORY_MD_PATH)
            _refresh_system_prompt(ctx)
            return "Forgotten." if ok else "No such fact."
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
    print("Ava is here. /memory /notes /reminders /look /review /quit")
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
```

- [ ] **Step 4:** `uv run pytest -q` — Expected: all PASS. Then `uv sync` to register the `ava` script.
- [ ] **Step 5 (live smoke once models pulled):** `uv run ava`, chat, `/remember`, `/memory`, reminder in 1 minute → notification fires.
- [ ] **Step 6: Commit** `git commit -am "feat: ava chat CLI with memory, intents, review"`

---

### Task 12: FastAPI memory proxy (OLV integration seam)

**Files:**
- Create: `ava/proxy.py`, `tests/test_proxy.py`

**Interfaces:**
- Consumes: `build_system_prompt`, `load_persona`, `MemoryStore`.
- Produces: `prepare_upstream_request(body: dict, facts: list[str]) -> dict` (pure): prepends/replaces system message with persona+memory; if any message has an `image_url` part → `body["model"] = VISION_MODEL`, else `CODER_MODEL`. FastAPI `app` with `POST /v1/chat/completions` forwarding to Ollama (supports `"stream": true` passthrough) and `GET /health`. Entry: `uv run uvicorn ava.proxy:app --port 8100`.

- [ ] **Step 1: failing tests**

```python
# tests/test_proxy.py
from ava.config import CODER_MODEL, VISION_MODEL
from ava.proxy import prepare_upstream_request

def test_injects_system_and_default_model():
    body = {"messages": [{"role": "user", "content": "hi"}]}
    out = prepare_upstream_request(body, ["Prefers Python"])
    assert out["model"] == CODER_MODEL
    assert out["messages"][0]["role"] == "system"
    assert "Prefers Python" in out["messages"][0]["content"]

def test_replaces_existing_system_message():
    body = {"messages": [{"role": "system", "content": "olv persona"},
                          {"role": "user", "content": "hi"}]}
    out = prepare_upstream_request(body, [])
    systems = [m for m in out["messages"] if m["role"] == "system"]
    assert len(systems) == 1 and "olv persona" not in systems[0]["content"]

def test_image_routes_to_vision_model():
    body = {"messages": [{"role": "user", "content": [
        {"type": "text", "text": "what is this"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA"}},
    ]}]}
    assert prepare_upstream_request(body, [])["model"] == VISION_MODEL
```

- [ ] **Step 2:** run — FAIL. **Step 3: implement**

```python
# ava/proxy.py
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
    system = {"role": "system", "content": build_system_prompt(load_persona(), facts)}
    body["messages"] = [system] + messages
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
```

- [ ] **Step 4:** run — PASS. **Step 5 (live smoke once models pulled):** start `uv run uvicorn ava.proxy:app --port 8100 &`, then `curl -s localhost:8100/v1/chat/completions -d '{"messages":[{"role":"user","content":"hi"}]}' -H 'Content-Type: application/json'` — Expected: OpenAI-format JSON answer mentioning nothing about clouds. `curl localhost:8100/health` → `{"ok":true}`.
- [ ] **Step 6: Commit** `git commit -am "feat: OpenAI-compatible memory proxy for OLV"`

---

### Task 13: Open-LLM-VTuber setup (avatar + voice, config-only)

**Files:** `Open-LLM-VTuber/` (cloned, gitignored), its `conf.yaml`

This task is configuration + verification, not TDD. Exact YAML keys vary by release — always mirror the shipped `conf.yaml`/template in the pinned version; the settings below state the *target values*.

- [ ] **Step 1:** Clone + pin: `git clone https://github.com/Open-LLM-VTuber/Open-LLM-VTuber.git` into the project dir, `cd Open-LLM-VTuber`, `git tag --sort=-creatordate | head -5`, checkout the newest **v1.x** release tag (pin it; avoid unreleased v2 work). Then `uv sync` inside it.
- [ ] **Step 2:** Configure `conf.yaml`:
  - LLM: the OpenAI-compatible provider (`openai_compatible_llm`) with `base_url: http://127.0.0.1:8100/v1`, `model: qwen2.5-coder:7b` (name is cosmetic — the proxy picks the real model), no API key needed (`sk-local`).
  - ASR: a local whisper option (`whisper_cpp` or `faster_whisper`), English `base`/`small` model.
  - TTS: a LOCAL engine only (e.g. `sherpa_onnx_tts` with a kokoro voice, or piper if supported in the pinned release). **Never `edge_tts`** (cloud).
  - Persona/system prompt in OLV: leave minimal — the proxy injects Ava's persona anyway.
  - **Disable** any browser-control / computer-control / agent task-execution features.
- [ ] **Step 3:** Start the proxy (`uv run uvicorn ava.proxy:app --port 8100`) and OLV (`uv run run_server.py` per its README). Open the web UI, enable **pet mode / desktop pet** (transparent, always-on-top), drag to bottom-right.
- [ ] **Step 4 (verification):** speak → she transcribes → answers in Ava's persona (proof the proxy injection works: ask "what do you remember about me?" and she should recite `/memory` bullets) → speaks with lip-sync. With Wi-Fi OFF, the whole loop still works (proves 100% local).
- [ ] **Step 5:** Document the pinned tag + config choices in `README.md`. Commit README: `git commit -am "docs: OLV setup and pinned version"`

---

### Task 14: End-to-end verification checklist

- [ ] `uv run pytest -q` — all green.
- [ ] CLI: chat, `/remember`, `/memory`, `/forget`, hand-edit `data/memory.md` + confirm `import_markdown` path works via a small `uv run python` snippet.
- [ ] "make a note: ..." and "remind me to X in 1 minute" → note stored; notification fires ~1 min later.
- [ ] `/look what app is on screen?` → vision model answers (watch RAM: coder unloads, VL loads).
- [ ] `/review ava/config.py any bugs?` and clipboard mode → teaching-style review, no full rewrites.
- [ ] Proxy + OLV: avatar in corner, voice loop works, persona + memory present, Wi-Fi-off test passes.
- [ ] Update README.md with usage guide. Final commit.
