# SPDX-License-Identifier: GPL-2.0-or-later
"""What a conversation shows, as plain data: no window toolkit here, so any window can draw it and tests can read it.
cells() gives one tuple per thing to draw:
  ("label", words, "stamp" | "note")
  ("bubble" | "picture", words or file://, "you" | "them", up, down, marks)   up, down: joined to the one above, below
  ("again", id, why)                                                                a text that was not sent"""
import time
from datetime import timedelta
from . import history, talkback

PAUSE = timedelta(hours=1)                               # a new time stamp after this long


def cells(calls, current):
    """One conversation as the things to draw, the newest last: its past calls and texts, then the call happening now."""
    out = [] if calls or current else [("label", "No messages yet", "note")]
    rows = [(c["when"], side, text, tuple(c.get("marks") or ()), c) for c in calls for side, text in c["items"]]

    def together(a, b):                                  # one group: the same person, and no time stamp between
        return a[1] == b[1] != "note" and b[0] - a[0] <= PAUSE and a[0].date() == b[0].date()
    for i, row in enumerate(rows):
        when, side, text, marks, entry = row
        if not i or when - rows[i - 1][0] > PAUSE or when.date() != rows[i - 1][0].date():
            out.append(("label", f"{history.day_label(when)} {history.clock(when)}", "stamp"))
        if side == "note":
            out.append(("label", text, "note"))
            continue
        up, down = bool(i) and together(rows[i - 1], row), i + 1 < len(rows) and together(row, rows[i + 1])
        out.append(("picture" if text.startswith("file://") else "bubble", text, side, up, down, marks))
        if entry.get("state") == "failed":
            out.append(("again", entry["id"], entry.get("why", "")))
        elif i + 1 == len(rows) and entry["kind"] == "text" and side == "you" and not current and entry.get("state") != "sending":
            out.append(("label", "Sent", "stamp"))
    for c in current:
        out.append(("label", history.STAGES.get(c["stage"], c["stage"]), "stamp"))
        turns = talkback.unweave(c.get("heard", "")) or [("them", "...")]
        for side, text in turns + ([("them", "...")] if turns[-1][0] == "you" else []):
            out.append(("bubble", text, side, False, False, ()))
    return out


def keyed(calls, current):
    """[(key, cell)]: the same key for the same thing the next time, so that a window can keep what it has drawn."""
    out, count, live = [], {}, len(cells([], current)) if current else 0
    drawn = cells(calls, current)
    for i, cell in enumerate(drawn):
        if i >= len(drawn) - live:                       # their words are still growing: it is the place that stays
            out.append((f"live {i - len(drawn) + live} {cell[0]}", cell))
            continue
        same = cell[:3] if cell[0] in ("bubble", "picture") else cell[:2]
        count[same] = count.get(same, 0) + 1
        out.append((f"{same} {count[same]}", cell))
    return out


def since_text(since):
    s = int(time.time() - since)
    return f"{s // 60}:{s % 60:02d}"
