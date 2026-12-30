# SPDX-License-Identifier: GPL-2.0-or-later
"""A call that is the owner's own, as the bar in the window shows it: which call, its words, which buttons. No window toolkit here."""
from . import conversation, history
from .phone import ACTIVE, RINGING_IN, WAITING, WORDS


def view(phone, name, held):
    """held: Doorman has a caller. None: nothing to show. Else number, path, words, ringing, on, second: None or
    {"path", "words", "swap"}: the other call."""
    path, call = phone.current()
    if not call or held and not call["outgoing"]:
        return None
    number, on = history.pretty(call["number"]), call["state"] == ACTIVE
    out = {"number": number, "path": path, "ringing": call["state"] == RINGING_IN, "on": on, "second": None,
           "words": f"{name(number)} · " + (conversation.since_text(call["since"]) if on else WORDS.get(call["state"], ""))}
    where, other = phone.other(path)
    if other and on:
        waits = other["state"] in (RINGING_IN, WAITING)
        out["second"] = {"path": where, "swap": "Hold and answer" if waits else "Switch",
                         "words": name(history.pretty(other["number"])) + (" calls you" if waits else " · on hold")}
    return out
