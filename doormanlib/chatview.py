"""The conversation in doorman-window, in the manner of a phone's messages: theirs grey on the left, yours blue on the
right, a run of bubbles with one tail, the time in the middle after a pause, small grey notes between."""
import time
from datetime import timedelta
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk
from . import history, talkback

CSS = b"""
.bubble { padding: 7px 13px; border-radius: 18px; background: #e9e9eb; color: black; font-family: Inter, sans-serif; }
.bubble.dark { background: #3b3b3d; color: white; }
.bubble.you { background: #0a84ff; color: white; }
.bubble.last { border-bottom-left-radius: 5px; }
.bubble.you.last { border-bottom-left-radius: 18px; border-bottom-right-radius: 5px; }
.picture { border-radius: 18px; }
.mark { background: #e9e9eb; border-radius: 15px; padding: 2px 7px; font-size: 0.95em; border: 2px solid @window_bg_color; }
.mark.dark { background: #3b3b3d; }
.sent { font-size: 0.78em; font-weight: 600; opacity: 0.55; margin: 0 16px 8px 0; }
.threads row { border-radius: 10px; }
.threads .preview { font-size: 0.9em; opacity: 0.6; }
.threads .when { font-size: 0.82em; opacity: 0.55; }
.threads row:selected { background: #0a84ff; color: white; }
.threads row:selected .preview, .threads row:selected .when { opacity: 0.85; }
.who { font-weight: 700; }
.name { min-height: 40px; padding: 0 8px; }
.number { min-height: 40px; padding: 0 14px 0 10px; border-radius: 20px; background: alpha(#30b158, 0.2); }
.number image { color: #30b158; }
.more { min-height: 26px; padding: 0 8px; margin: 0 6px 4px 6px; font-weight: normal; font-size: 0.9em; }
.more label { opacity: 0.75; }
.second { background: alpha(currentColor, 0.08); border-radius: 14px; padding: 8px 12px; }
.key:checked { background: #0a84ff; color: white; }
.note { font-size: 0.82em; opacity: 0.6; margin: 6px 0; }
.stamp { font-size: 0.8em; opacity: 0.6; margin: 16px 0 6px 0; }
.pickup { background: #30b158; color: white; font-weight: bold; min-height: 52px; font-size: 1.15em; }
.pickup:hover { background: #3cc766; }
.key { min-width: 52px; min-height: 52px; font-size: 1.2em; padding: 0; }
.hangup { background: #ff453a; color: white; }
.compose { border-radius: 19px; padding: 2px 6px 2px 14px; min-height: 36px; background: transparent;
           border: 1px solid alpha(currentColor, 0.25); }
.send { background: #0a84ff; color: white; min-width: 30px; min-height: 30px; padding: 0; }
.plus { min-width: 30px; min-height: 30px; padding: 0; }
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


def picture(address, side):
    """A picture message; a tap opens it."""
    path = address.removeprefix("file://")
    try:
        texture = Gdk.Texture.new_from_filename(path)
    except GLib.Error:                                   # a film, a sound, or a file that is gone
        return bubble("Attachment: " + path.rsplit("/", 1)[-1], side)
    wide = min(280, texture.get_width())
    p = Gtk.Picture(paintable=texture, can_shrink=True, width_request=wide,
                    height_request=round(wide * texture.get_height() / texture.get_width()))
    frame = Gtk.Box(css_classes=["picture"], overflow=Gtk.Overflow.HIDDEN, margin_start=14, margin_end=14, margin_bottom=6,
                    halign=Gtk.Align.END if side == "you" else Gtk.Align.START)
    frame.append(p)
    tap = Gtk.GestureClick()
    tap.connect("released", lambda *_: Gio.AppInfo.launch_default_for_uri(address, None))
    frame.add_controller(tap)
    return frame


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


def marked(widget, side, marks, dark):
    """The reactions, on the upper corner of the message, towards the middle, as on an iPhone."""
    over = Gtk.Overlay(child=widget, margin_top=17, halign=widget.get_halign())
    signs = " ".join(dict.fromkeys(emoji for _who, emoji in marks))
    sign = label(signs, "mark", *(["dark"] if dark else []))
    sign.set_halign(Gtk.Align.START if side == "you" else Gtk.Align.END)
    sign.set_valign(Gtk.Align.START)
    inner = widget.get_margin_start() if side == "you" else widget.get_margin_end()
    (sign.set_margin_start if side == "you" else sign.set_margin_end)(max(0, inner - 25))
    sign.set_margin_top(-17)
    over.add_overlay(sign)
    return over


def fill(box, calls, current, dark=False):
    """Rebuilds one conversation: its past calls and texts, then the call happening now."""
    while (child := box.get_first_child()):
        box.remove(child)
    if not calls and not current:
        box.append(label("No messages yet", "note"))
    rows = [(c["when"], side, text, c.get("marks")) for c in calls for side, text in c["items"]]
    for i, (when, side, text, marks) in enumerate(rows):
        if not i or when - rows[i - 1][0] > PAUSE or when.date() != rows[i - 1][0].date():
            box.append(label(f"{history.day_label(when)} {history.clock(when)}", "stamp"))
        if side == "note":
            box.append(label(text, "note"))
            continue
        if text.startswith("file://"):
            one = picture(text, side)
        else:
            after = rows[i + 1] if i + 1 < len(rows) else None
            one = bubble(text, side, not after or after[1] != side or after[0] - when > PAUSE, dark=dark)
        box.append(marked(one, side, marks, dark) if marks else one)
    if calls and calls[-1]["kind"] == "text" and rows[-1][1] == "you" and not current:
        box.append(label("Sent", "sent", xalign=1.0))
    for c in current:
        box.append(label(history.STAGES.get(c["stage"], c["stage"]), "stamp"))
        turns = talkback.unweave(c.get("heard", "")) or [("them", "...")]
        for side, text in turns + ([("them", "...")] if turns[-1][0] == "you" else []):
            box.append(bubble(text, side, live=side == "them", dark=dark))


class Follow(Gtk.ScrolledWindow):
    """Scrolls to the newest message and stays there while the messages get their height: they have none yet when they are
    added, nor while the window is hidden. The owner scrolling up lets go of it."""
    def __init__(self, child):
        super().__init__(child=child, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.held, adj = True, self.get_vadjustment()
        adj.connect("changed", lambda _a: GLib.idle_add(self.settle, priority=GLib.PRIORITY_HIGH_IDLE))
        adj.connect("value-changed", self.moved)
        self.connect("map", lambda _w: self.to_bottom())             # it comes into sight: at the newest message

    def moved(self, adj):
        self.held = adj.get_value() + adj.get_page_size() >= adj.get_upper() - 2

    def settle(self):
        if self.held:
            adj = self.get_vadjustment()
            adj.set_value(adj.get_upper())
        return False

    def to_bottom(self):
        self.held = True
        self.settle()


def since_text(since):
    s = int(time.time() - since)
    return f"{s // 60}:{s % 60:02d}"
