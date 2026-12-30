"""Reads what doorman-window shows, with no window toolkit here so it can be tested: past calls from calls.log and the call
happening now from doorman-call.json (status.py), with texts (texts.log) mixed in by time. Each becomes chat items:
  ("them", text)  the caller's words, left like a chat; ("you", text) what you did, right;
  ("note", text)  a small grey line (hung up, not answered)."""
import json, os, re
from datetime import datetime
from . import reactions
from .clock import CLOCK
from .status import STATUS
from .talkback import unweave

STAGES = {"ringing": "Answering...", "greeting": "Doorman is talking to them", "ringing-owner": "They pressed 1: ringing you",
          "beep": "Leaving a message", "recording": "Leaving a message", "sorry": "Telling them you're busy"}


def past(messages, limit=200):
    """Newest last, like a chat."""
    try:
        with open(os.path.join(messages, "calls.log"), encoding="utf-8", errors="replace") as f:
            rows = f.read().splitlines()[-limit:]
    except OSError:
        rows = []                                      # no calls yet: there may be texts
    out = []
    for row in rows:
        parts = row.split("\t") + [""] * 5
        try:
            when = datetime.strptime(parts[0], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        out.append({"when": when, "line": parts[1], "number": pretty(parts[2]), "outcome": parts[3], "detail": parts[4],
                    "items": items(parts[3], parts[4]), "kind": "call"})
    return reactions.fold(sorted(out + texts(messages, limit), key=lambda e: e["when"])[-limit:])


def texts(messages, limit=200):
    """texts.log (doormanlib/texts.py): incoming texts on the left like the caller's words, yours on the right."""
    try:
        with open(os.path.join(messages, "texts.log"), encoding="utf-8", errors="replace") as f:
            rows = f.read().splitlines()[-limit:]
    except OSError:
        return []
    out = []
    for row in rows:
        parts = row.split("\t", 3) + [""] * 4
        try:
            when = datetime.strptime(parts[0], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        if parts[3].lstrip().startswith("//VVM:"):          # the carrier's, to a voicemail program (texts.is_machine)
            continue
        out.append({"when": when, "number": pretty(parts[2]), "kind": "text",
                    "items": [("you" if parts[1] == "out" else "them", parts[3])]})
    return out


def items(outcome, detail):
    pressed = outcome.endswith(" (pressed 1)")
    outcome = outcome.removesuffix(" (pressed 1)")
    said = [("them", "Pressed 1")] if pressed else []
    m = re.match(r"left a message \((\d+) s\)", outcome)
    detail = " ".join(detail.replace("[BLANK_AUDIO]", "").split())     # whisper's word for silence
    if m:
        if detail and not detail.endswith(".wav"):
            return said + unweave(detail)
        return said + [("them", f"Voice message, {m.group(1)} s (no text)")]
    if outcome.startswith("you picked up") or outcome == "you took the call":
        return said + [("you", "You picked up")]
    m = re.match(r"you called(?: \((\d+) s\))?", outcome)
    if m:
        length = m.group(1) and int(m.group(1))
        return [("you", f"You called, {length // 60}:{length % 60:02d}" if m.group(1) else "You called, no answer")]
    m = re.match(r"you answered \((\d+) s\)", outcome)
    if m:
        return [("note", f"Call, {int(m.group(1)) // 60}:{int(m.group(1)) % 60:02d}")]
    short = outcome.split(" (")[0]                     # "not answered (picked up on the phone, ...)" -> "not answered"
    return said + [("note", short[:1].upper() + short[1:])]


def pretty(number):
    """+15555550142 / 5555550142 -> (555) 555-0142; anything else as it came."""
    d = number[2:] if number.startswith("+1") else number[1:] if len(number) == 11 and number[0] == "1" else number
    if len(d) == 10 and d.isdigit():
        return f"({d[:3]}) {d[3:6]}-{d[6:]}"
    return number


def now(path=STATUS):
    try:
        with open(path) as f:
            return json.load(f).get("calls", [])
    except (OSError, ValueError):
        return []


def day_label(when, today=None):
    today = today or datetime.now().date()
    days = (today - when.date()).days
    return "Today" if days == 0 else "Yesterday" if days == 1 else when.strftime("%a %b %-d") if days < 7 \
        else when.strftime("%b %-d, %Y")


def clock(when):
    return CLOCK.text(when)
