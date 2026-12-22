"""The conversation in doorman-window, in the manner of a phone's messages: theirs grey on the left, yours blue on the
right, a run of bubbles with one tail, the time in the middle after a pause, small grey notes between."""
import time
from datetime import timedelta
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk
from . import history

CSS = b"""
.bubble { padding: 8px 13px; border-radius: 19px; background: #e9e9eb; color: black; font-size: 1.08em; }
.bubble.dark { background: #3b3b3d; color: white; }
.bubble.you { background: #0a84ff; color: white; }
.bubble.last { border-bottom-left-radius: 5px; }
.bubble.you.last { border-bottom-left-radius: 19px; border-bottom-right-radius: 5px; }
.bubble.live { background: #30b158; color: white; }
.note { font-size: 0.82em; opacity: 0.6; margin: 6px 0; }
.stamp { font-size: 0.8em; opacity: 0.6; margin: 16px 0 6px 0; }
.pickup { background: #30b158; color: white; font-weight: bold; min-height: 52px; font-size: 1.15em; }
.pickup:hover { background: #3cc766; }
.key { min-width: 52px; min-height: 52px; font-size: 1.2em; padding: 0; }
.hangup { background: #ff453a; color: white; }
.compose { border-radius: 19px; padding: 2px 6px 2px 14px; min-height: 36px; background: transparent;
           border: 1px solid alpha(currentColor, 0.25); }
.send { background: #0a84ff; color: white; min-width: 30px; min-height: 30px; padding: 0; }
.send:disabled { background: alpha(currentColor, 0.2); }
"""
PAUSE = timedelta(hours=1)                               # a new time stamp after this long


def load_css():
    p = Gtk.CssProvider()
    p.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def label(text, *classes, xalign=0.5):
    w = Gtk.Label(label=text, xalign=xalign, wrap=True, css_classes=list(classes))
    w.set_wrap_mode(2)                                   # word, then char
    return w


def bubble(text, side, last=True, live=False, dark=False):
    kinds = [name for name, on in (("you", side == "you"), ("last", last), ("live", live), ("dark", dark)) if on]
    b = label(text, "bubble", *kinds, xalign=0.0)
    b.set_selectable(True)
    b.set_can_focus(False)
    b.set_halign(Gtk.Align.END if side == "you" else Gtk.Align.START)
    b.set_margin_start(90 if side == "you" else 14)
    b.set_margin_end(14 if side == "you" else 90)
    b.set_margin_bottom(8 if last else 0)
    return b


def fill(box, calls, current, dark=False):
    """Rebuilds one conversation: its past calls and texts, then the call happening now."""
    while (child := box.get_first_child()):
        box.remove(child)
    if not calls and not current:
        box.append(label("No messages yet", "note"))
    rows = [(c["when"], side, text) for c in calls for side, text in c["items"]]
    for i, (when, side, text) in enumerate(rows):
        if not i or when - rows[i - 1][0] > PAUSE or when.date() != rows[i - 1][0].date():
            box.append(label(f"{history.day_label(when)} {history.clock(when)}", "stamp"))
        if side == "note":
            box.append(label(text, "note"))
            continue
        after = rows[i + 1] if i + 1 < len(rows) else None
        box.append(bubble(text, side, not after or after[1] != side or after[0] - when > PAUSE, dark=dark))
    for c in current:
        box.append(label(history.STAGES.get(c["stage"], c["stage"]), "stamp"))
        box.append(bubble(c.get("heard") or "...", "them", live=True))


def since_text(since):
    s = int(time.time() - since)
    return f"{s // 60}:{s % 60:02d}"
