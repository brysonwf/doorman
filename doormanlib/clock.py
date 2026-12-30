# SPDX-License-Identifier: GPL-2.0-or-later
"""12 or 24 hours, as the clock in KDE's bar shows it: the same setting (Settings, Date & Time), and 24 hours where nothing is set."""
import os, re


def files():
    first = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return [os.path.join(d, "kdeglobals") for d in [first] + (os.environ.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(":")]


def twelve():
    for path in files():
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                part = re.search(r"^\[Locale\]\s*$(.*?)(?=^\[|\Z)", f.read(), re.M | re.S)
        except OSError:
            continue
        found = part and re.search(r"^TimeFormat(?:\[\$\w+\])?[ \t]*=[ \t]*(.*)$", part[1], re.M)
        if found:
            return "ap" in found[1].lower()
    return False


class Clock:
    """Asked for every line of a conversation: the setting is read once a look, not once a line."""
    half = None

    def look(self):
        self.half = twelve()
        return self.half

    def text(self, when):
        """datetime -> "14:05" or "2:05 PM"."""
        return when.strftime("%-I:%M %p" if (self.look() if self.half is None else self.half) else "%H:%M")


CLOCK = Clock()
