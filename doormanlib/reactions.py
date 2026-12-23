"""Reactions: an iPhone or Google Messages tells a phone without iMessage or RCS about a "like" with a text that repeats
the whole message: Liked "See you at 5". Here they become what they were: an emoji on the message itself."""
import re

WORDS = {"liked": "\U0001f44d", "loved": "\u2764\ufe0f", "disliked": "\U0001f44e", "laughed at": "\U0001f602",
         "emphasized": "\u203c\ufe0f", "emphasised": "\u203c\ufe0f", "questioned": "\u2753"}
TAKEN = {"like": "liked", "heart": "loved", "dislike": "disliked", "laugh": "laughed at", "exclamation": "emphasized",
         "question mark": "questioned"}
THINGS = r"(?P<thing>(?:an?|the) (?:image|picture|photo|movie|video|attachment|sticker|audio message|voice message))"
QUOTE = r"[\u201c\"](?P<said>.*)[\u201d\"]\s*"
SIGN = r"(?P<sign>[0-9#*]\ufe0f?\u20e3|\u2139\ufe0f?|(?=[^\x00-\x7f])[^\w\s\u201c\"]{1,12})"    # many characters can be one emoji
FORMS = [re.compile(p, re.I | re.S) for p in (
    rf"(?P<word>{'|'.join(WORDS)}) (?:{QUOTE}|{THINGS})",               # iPhone
    rf"reacted {SIGN} to (?:{QUOTE}|{THINGS})",                         # iPhone, any emoji
    rf"(?P<gone>removed) (?:an? (?P<taken>{'|'.join(TAKEN)})|{SIGN})(?: reaction)? from (?:{QUOTE}|{THINGS})",
    rf"{SIGN} to (?:{QUOTE}|{THINGS})(?P<gone>removed)?")]              # Google Messages
LEAST = 8                                                               # letters of a shortened quote that must agree


def plain(text):
    """For comparing: without the invisible characters Google adds, spaces as one, one kind of quotes."""
    text = re.sub("[\u200b\u200c\u2060\ufeff]", "", str(text)).replace("\u2019", "'").replace("\u2018", "'")
    return " ".join(text.replace("\u201c", '"').replace("\u201d", '"').split())


def read(text):
    """(emoji, what it was about, or None for a picture, taken back?) of a reaction text, or None: an ordinary text."""
    text = " ".join(re.sub("[\u200b\u200c\u2060\ufeff]", "", str(text)).split())
    for form in FORMS:
        m = form.fullmatch(text)
        if m:
            g = m.groupdict()
            word = g.get("word") or TAKEN.get((g.get("taken") or "").lower())
            return WORDS[word.lower()] if word else g["sign"].strip(), \
                None if g["said"] is None else plain(g["said"]), bool(g.get("gone"))
    return None


def same(said, text):
    """The quote is this message, whole or cut short with dots."""
    text = plain(text)
    start = re.sub(r"\s*(\u2026|\.\.\.)$", "", said)
    return said == text or start != said and len(start) >= LEAST and text.startswith(start)


def fold(entries):
    """entries: one or many people's, oldest first. A reaction goes onto the last message it can be about, as
    entry["marks"], a list of (who, emoji), and is no message any more. About a message that is not here: it stays, short."""
    out = []
    for entry in entries:
        side, text = entry["items"][-1] if entry["items"] else ("", "")
        found = read(text) if entry["kind"] == "text" else None
        if not found:
            out.append(entry)
            continue
        emoji, said, gone = found
        about = [e for e in out if e["kind"] == "text" and e["number"] == entry["number"] and
                 (e["items"][0][1].startswith("file://") if said is None else same(said, e["items"][0][1]))]
        about = [e for e in about if e["items"][0][0] != side] or about     # rather the other one's message
        if about:
            marks = [m for m in about[-1].get("marks", []) if m[0] != side]     # one each: a new one replaces it
            about[-1]["marks"] = marks if gone else [*marks, (side, emoji)]
        elif not gone:
            out.append({**entry, "items": [(side, f"{emoji} {short(said)}")]})
    return out


def short(said):
    """A few words of the message, enough to know it again."""
    if said is None:
        return "to a picture"
    return f"to \u201c{said if len(said) <= 34 else said[:32].rstrip() + chr(0x2026)}\u201d"


def notice(text):
    """What a notification says: not the whole message again. None: they only took a reaction back."""
    found = read(text)
    if not found:
        return text
    emoji, said, gone = found
    return None if gone else f"{emoji} {short(said)}"
