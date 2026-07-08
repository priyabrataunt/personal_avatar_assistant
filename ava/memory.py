import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class Fact:
    id: int
    text: str
    category: str
    created_at: str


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


class MemoryStore:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'general',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                due_at TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0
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
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines) + "\n")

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
