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
