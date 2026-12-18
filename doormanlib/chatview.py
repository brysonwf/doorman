"""The chat look of doorman-window (Bryson 2026-12-17: "should kind of look like this chat"): the caller's words in
bubbles on the left, what you did on the right, small grey notes between, a day header, newest at the bottom."""
import time
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gdk
from . import history

CSS = b"""
.bubble { padding: 9px 14px; border-radius: 18px; background: alpha(currentColor, 0.09); }
.bubble.you { background: @accent_bg_color; color: @accent_fg_color; }
.bubble.live { background: alpha(@success_color, 0.18); }
.who { font-size: 0.85em; opacity: 0.7; margin: 8px 12px 2px 12px; }
.note { font-size: 0.85em; opacity: 0.6; margin: 6px 0; }
.day { font-size: 0.8em; font-weight: bold; opacity: 0.55; margin: 14px 0 4px 0; }
.pickup { background: #26a269; color: white; font-weight: bold; min-height: 52px; font-size: 1.15em; }
.pickup:hover { background: #2ec27e; }
"""


def load_css():
    p = Gtk.CssProvider()
    p.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def label(text, *classes, xalign=0.0, markup=False):
    w = Gtk.Label(xalign=xalign, wrap=True, selectable=False)
    w.set_wrap_mode(2)                                   # word, then char
    (w.set_markup if markup else w.set_text)(text)
    for c in classes:
        w.add_css_class(c)
    return w


def bubble(text, side, live=False):
    b = label(text, "bubble", *(["you"] if side == "you" else []), *(["live"] if live else []))
    b.set_halign(Gtk.Align.END if side == "you" else Gtk.Align.START)
    b.set_margin_start(60 if side == "you" else 8)
    b.set_margin_end(8 if side == "you" else 60)
    return b


def who(number, when_text, side="them"):
    w = label(f"<b>{_esc(number)}</b>  {when_text}", "who", markup=True,
              xalign=1.0 if side == "you" else 0.0)
    return w


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fill(box, calls, current):
    """Rebuilds the chat: past calls, then the call happening now."""
    while (child := box.get_first_child()):
        box.remove(child)
    if not calls and not current:
        box.append(label("No calls or texts yet. When someone calls, Doorman answers and you'll see what they say here.",
                         "note", xalign=0.5))
    day = None
    for c in calls:
        d = history.day_label(c["when"])
        if d != day:
            box.append(label(d, "day", xalign=0.5))
            day = d
        when = history.clock(c["when"]) + (" · text" if c.get("kind") == "text" else "")
        add_call(box, c["number"], when, c["items"])
    for c in current:
        if day != "Today":
            box.append(label("Today", "day", xalign=0.5))
            day = "Today"
        heard = c.get("heard") or "..."
        box.append(who(history.pretty(c["number"]), f"now · {history.STAGES.get(c['stage'], c['stage'])}"))
        box.append(bubble(heard, "them", live=True))


def add_call(box, number, when_text, items):
    shown_who = False
    for side, text in items:
        if side == "note":
            box.append(label(f"{_esc(number)} · {_esc(text)} · {when_text}", "note", xalign=0.5, markup=True))
            continue
        if not shown_who and (side == "them" or len(items) == 1):         # your own text: its number + time too
            box.append(who(number, when_text, side))
            shown_who = True
        box.append(bubble(text, side))


def since_text(since):
    s = int(time.time() - since)
    return f"{s // 60}:{s % 60:02d}"
