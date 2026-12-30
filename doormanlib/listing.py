# SPDX-License-Identifier: GPL-2.0-or-later
"""Who stands in the list, in which order and with which words, as plain data: no window toolkit here."""
import re
from . import contacts, history, texts

ORDERS = ("recent", "name")


def typed_number(text):
    """The number in the search box as the conversations have it, or None: it is a name, or too short to write to."""
    digits = re.sub(r"\D", "", text)
    return history.pretty(texts.dialable(text)) if len(digits) >= 3 and re.fullmatch(r"[\d\s()+.-]+", text) else None


def everyone(people, talks, order="recent", callers=()):
    """[(number, its calls and texts)]: the conversations, and the contacts that have none yet, in the chosen order."""
    having = dict(talks)
    out = [*talks, *((n, []) for n in people.listed() if n not in having and n != people.me)]
    if order == "name":
        out.sort(key=lambda r: (people.name(r[0]) == r[0], people.name(r[0]).lower()))
    else:                                                # who is calling now is the newest
        out.sort(key=lambda r: r[0] not in callers)
    return out


def rows(people, talks, search="", order="recent", callers=()):
    """[(number, second line, time or day, new, name)]. new: a number typed in the search box that nobody has yet."""
    wanted = search.strip().lower()
    typed = typed_number(wanted)
    digits = re.sub(r"\D", "", wanted) if typed else None
    out, everybody = [], everyone(people, talks, order, callers)
    if typed and typed not in dict(everybody):
        out.append((typed, "New message", None, True, None))
    for number, entries in everybody:
        said = " ".join(text for e in entries for _side, text in e["items"])
        if wanted and wanted not in f"{people.name(number)} {number} {said}".lower() and number != typed \
                and not (digits and digits in re.sub(r"\D", "", number)):
            continue
        second, side = number if people.named(number) else "Added automatically", None
        if entries:
            when = entries[-1]["when"]
            day = history.day_label(when)
            second, side = contacts.last_line(entries[-1]), history.clock(when) if day == "Today" else day
        if number in callers:
            second, side = "Calling now", None
        out.append((number, "Blocked" if people.blocked(number) else second, side, False, people.name(number)))
    return out
