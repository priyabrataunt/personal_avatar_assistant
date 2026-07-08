from datetime import datetime, timedelta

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
