# SPDX-License-Identifier: GPL-2.0-or-later
"""What the window is about right now: whose conversation is open, who is on the line, what has changed since the last look.
No window toolkit here: the window asks look() twice a second and does what it answers."""
import os, time
from . import contacts, conversation, history, talkback, texts
from .clock import CLOCK
from .screener import TAKE
from .status import STATUS

DRAW, CALL, OVER = "draw", "call", "over"           # draw again; someone is calling: show it; the last call has ended


def changed(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return 0


class State:
    def __init__(self, messages, people, phone, outbox):
        self.messages, self.people, self.phone, self.outbox = messages, people, phone, outbox
        self.number, self.past, self.talks, self.callers, self.calling, self.seen = None, [], [], [], False, None

    def look(self, current, mine):
        """current: Doorman's calls (history.now()); mine: the number of a call that is the owner's own, or None.
        What the window has to do, in this order: some of CALL, OVER, DRAW."""
        self.people.me = history.pretty(self.phone.own) if self.phone.own else None
        self.people.fresh("")                         # the settings may have added some
        stamp = (*self.stamp(), mine, self.people.me, self.people.read, CLOCK.look())
        if stamp == self.seen:
            return []
        self.seen, todo = stamp, []
        waiting = self.outbox.entries()               # first: what it writes down is in the past then
        self.past = history.past(self.messages)
        self.callers = [history.pretty(c["number"]) for c in current] + ([mine] if mine else [])
        self.people.seen([e["number"] for e in self.past] + self.callers)
        self.talks = contacts.threads(self.past + waiting)
        if self.callers and not (self.calling and self.number in self.callers):
            self.number = self.number if self.number in self.callers else self.callers[-1]
            todo.append(CALL)
        elif self.number is None and self.talks:
            self.number = self.talks[0][0]
        if self.calling and not self.callers:
            todo.append(OVER)
        self.calling = bool(self.callers)
        return todo + [DRAW]

    def stamp(self):
        """Another one: a call or a text was written down, or Doorman's call moved on."""
        return tuple(map(changed, (STATUS, os.path.join(self.messages, "calls.log"), os.path.join(self.messages, "texts.log"))))

    def sent_one(self):
        """Something is on its way: it is in its conversation now."""
        self.talks = contacts.threads(self.past + self.outbox.entries())

    def keyed(self, current):
        """The open conversation, [(key, thing to draw)] as conversation.py has them."""
        return conversation.keyed(dict(self.talks).get(self.number, []), [c for c in current if history.pretty(c["number"]) == self.number])

    def held(self, current, number=None):
        """Doorman has them on the line, so what is typed is said to them."""
        return any(history.pretty(c["number"]) == (number or self.number) for c in current)

    def stage(self, current):
        """The line over the Pick up button."""
        c = current[-1]
        number = history.pretty(c["number"])
        said = " · type, and Doorman says it" if number == self.number else ""
        return f"{self.people.name(number)} · {history.STAGES.get(c['stage'], c['stage'])} · {conversation.since_text(c['since'])}{said}"

    def send(self, text, done):
        """done(what went wrong, or None) only for words said on the line. True: it goes into the conversation at once."""
        if self.held(history.now()):
            talkback.ask(self.number, text, done)
            return False
        self.outbox.add(self.number, text)
        return True


def picking_up():
    return os.path.exists(TAKE)


def pick_up():
    open(TAKE, "w", encoding="ascii").close()


def real(number):
    """Not "unknown"."""
    return bool(number) and any(ch.isdigit() for ch in number)


def link(word):
    """What tel:, sms:, --dial, --show and --settings ask for: ("open" | "dial", number), ("settings" | "keypad" | "contacts" | "recent", None),
    or None. A link only opens the conversation; only the owner's own --dial calls."""
    kind, _colon, rest = word.partition(":")
    if kind == "settings":
        return "settings", None
    if kind == "show":
        return rest if rest in ("keypad", "contacts") else "recent", None
    number = history.pretty(texts.dialable(rest.split("?")[0]))
    return ("dial" if kind == "dial" else "open", number) if real(number) else None


class Draft:
    """The message box: a phone's keyboard keeps the last word underlined, not yet in the box, and hands it over late."""
    KEPT = .5                                         # seconds

    def __init__(self, clock=time.monotonic):
        self.clock, self.half, self.late = clock, "", ("", 0)

    def words(self, text, at):
        """All that is to be sent: the box, with the underlined word where the cursor is."""
        return (text[:at] + self.half + text[at:]).strip()

    def sent(self):
        self.late, self.half = (self.half.strip(), self.clock() + self.KEPT), ""

    def leftover(self, text):
        """The keyboard hands over the word that has been sent already: once."""
        word, until = self.late
        if word and text.strip() == word and self.clock() < until:
            self.late = ("", 0)
            return True
        return False
