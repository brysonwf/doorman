# SPDX-License-Identifier: GPL-2.0-or-later
"""What the settings page can change, without the page: no window toolkit here. later(ms, fn) and stop(id) are the program's timers."""
import os, subprocess
from . import contacts, history
from .config import load_config, write

NUMBERS = (("answer_seconds", "Answer after (seconds)", 0, 30, 1), ("max_message_seconds", "Longest message (seconds)", 15, 600, 5))
SETTLE = 1000                                                    # ms: one restart for a row of clicks


def switch(what):
    """doorman-switch on|off|status (call screening); "off" when it is not installed (tests)."""
    try:
        return subprocess.run(["doorman-switch", what], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return "off"


class Options:
    def __init__(self, path, later, stop):
        self.path, self.later, self.stop, self.waiting = path, later, stop, None
        cfg = load_config(path)
        self.screening = switch("status") == "on"
        self.notes = bool(cfg["notify"].strip())
        self.numbers = {key: cfg.getfloat(key) for key, *_ in NUMBERS}

    def screen(self, on):
        switch("on" if on else "off")

    def number(self, key, value):
        self._write(key, int(value))

    def notify(self, on):
        for key in ("notify", "live_notify"):
            self._write(key, None if on else "")

    def _write(self, key, value):
        write(self.path, key, value)
        if self.waiting:
            self.stop(self.waiting)
        self.waiting = self.later(SETTLE, self.restart)

    def restart(self):
        """Doorman reads these at its start; never amid a call."""
        self.waiting = None
        if not history.now():
            subprocess.Popen(["systemctl", "--user", "try-restart", "doorman.service"])
        return False

    def take_cards(self, file):
        """A .vcf file into the contacts. What to say about it."""
        try:
            with open(file, encoding="utf-8", errors="replace") as f:
                count = contacts.Contacts(os.path.join(os.path.dirname(self.path), "contacts.json")).add_cards(f.read())
        except OSError as e:
            return f"Not imported: {e}"
        return f"{count} numbers added"
