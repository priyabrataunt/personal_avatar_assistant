from datetime import datetime, timedelta

from ava.intents import extract_memory_suggestion, parse_intent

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
