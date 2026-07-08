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
