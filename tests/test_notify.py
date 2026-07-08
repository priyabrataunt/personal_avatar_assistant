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
