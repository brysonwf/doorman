"""The conversation in doorman-window, in the manner of a phone's messages: theirs grey on the left, yours blue on the
right, a run of bubbles with one tail, the time in the middle after a pause, small grey notes between."""
import time
from datetime import timedelta
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Graphene, Gtk
from . import history, talkback

CSS = b"""
.bubble { padding: 7px 13px; border-radius: 18px; background: #e9e9eb; color: black; font-family: Inter, sans-serif; }
.bubble.dark { background: #3b3b3d; color: white; }
.bubble.you { background: #0a84ff; color: white; }
.bubble.last { border-bottom-left-radius: 5px; }
.bubble.you.last { border-bottom-left-radius: 18px; border-bottom-right-radius: 5px; }
.picture { border-radius: 18px; }
.them.up { border-top-left-radius: 4px; }
.them.down { border-bottom-left-radius: 4px; }
.you.up { border-top-right-radius: 4px; }
.you.down { border-bottom-right-radius: 4px; }
.mark { background: #e9e9eb; border-radius: 15px; padding: 2px 7px; font-size: 0.95em; border: 2px solid @window_bg_color; }
.mark.dark { background: #3b3b3d; }
window.over { border-radius: 0; box-shadow: none; }
.threads row { border-radius: 10px; }
.threads .preview { font-size: 0.9em; opacity: 0.6; }
.threads .when { font-size: 0.82em; opacity: 0.55; }
.threads row:selected { background: #0a84ff; color: white; }
.threads row:selected .preview, .threads row:selected .when { opacity: 0.85; }
.who { font-weight: 700; }
/* A finger needs 42 points (7 mm on a Surface Duo), for the main things 54 (9 mm): the button is that big, what is drawn in it is not */
.name { min-height: 42px; padding: 0 8px; }
.number { min-height: 54px; padding: 0 4px; background: none; box-shadow: none; }
.number > * { min-height: 40px; padding: 0 14px 0 10px; border-radius: 20px; background: alpha(#30b158, 0.2); }
.number:hover > * { background: alpha(#30b158, 0.3); }
headerbar button.flat:not(.number):not(.name), headerbar button.back, headerbar .back button, .tool, .orders > button { min-width: 42px; min-height: 42px; }
.find { min-height: 42px; }
spinbutton > button { min-width: 42px; min-height: 42px; }
.number image { color: #30b158; }
.more { padding: 0 8px; margin: 0 6px 6px 6px; font-size: 0.9em; }
.more label { opacity: 0.75; }
.second { background: alpha(currentColor, 0.08); border-radius: 14px; padding: 8px 12px; }
.key:checked { background: #0a84ff; color: white; }
.note { font-size: 0.82em; opacity: 0.6; margin: 6px 0; }
.stamp { font-size: 0.8em; opacity: 0.6; margin: 16px 0 6px 0; }
.again { font-size: 0.8em; font-weight: normal; color: #ff453a; min-height: 42px; margin: 0; }
.pickup { background: #30b158; color: white; font-weight: bold; min-height: 54px; font-size: 1.15em; }
.pickup:hover { background: #3cc766; }
.key { min-width: 54px; min-height: 54px; font-size: 1.2em; padding: 0; }
.hangup { background: #ff453a; color: white; }
.compose { border-radius: 19px; padding: 2px 6px 2px 14px; min-height: 36px; background: transparent;
           border: 1px solid alpha(currentColor, 0.25); }
.send, .plus { background: none; box-shadow: none; min-width: 54px; min-height: 54px; padding: 0; }
.plus { min-width: 42px; }
.send image, .plus image { min-width: 30px; min-height: 30px; border-radius: 15px; background: alpha(@window_fg_color, 0.1); }
.send image { background: #0a84ff; color: white; }
.send:active image, .plus:active image { opacity: 0.6; }
.send:disabled image { background: alpha(@window_fg_color, 0.1); color: alpha(@window_fg_color, 0.4); }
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
    frame = Gtk.Box(css_classes=["picture"], overflow=Gtk.Overflow.HIDDEN, margin_start=14, margin_end=14,
                    halign=Gtk.Align.END if side == "you" else Gtk.Align.START)
    frame.append(Adw.Clamp(child=p, maximum_size=wide, tightening_threshold=wide))       # or it shrinks once the page is full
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
    b.set_margin_bottom(10 if last else 0)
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


def cells(calls, current, dark=False):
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
        out.append(("picture" if text.startswith("file://") else "bubble", text, side, up, down, dark, marks))
        if entry.get("state") == "failed":
            out.append(("again", entry["id"], entry.get("why", "")))
        elif i + 1 == len(rows) and entry["kind"] == "text" and side == "you" and not current and entry.get("state") != "sending":
            out.append(("label", "Sent", "stamp"))
    for c in current:
        out.append(("label", history.STAGES.get(c["stage"], c["stage"]), "stamp"))
        turns = talkback.unweave(c.get("heard", "")) or [("them", "...")]
        for side, text in turns + ([("them", "...")] if turns[-1][0] == "you" else []):
            out.append(("bubble", text, side, False, False, dark, ()))
    return out


def build(cell, again):
    kind, what, *more = cell
    if kind == "label":
        return label(what, *more)
    if kind == "again":
        button = Gtk.Button(label="Not sent. Tap to try again", css_classes=["flat", "again"], halign=Gtk.Align.CENTER, focus_on_click=False,
                            tooltip_text=more[0])
        button.connect("clicked", lambda _b: again(what))
        return button
    side, up, down, dark, marks = more
    one = picture(what, side) if kind == "picture" else bubble(what, side, not down, dark=dark)
    if not isinstance(one, Gtk.Label):
        one.set_margin_bottom(0 if down else 10)
    for name, on in (("up", up), ("down", down), (side, True)):
        if on:
            one.add_css_class(name)
    return marked(one, side, marks, dark) if marks else one


def fill(box, drawn, again=lambda ident: None):
    """Draws what is new or different since the last time. True: the conversation only went on, at its end."""
    before = getattr(box, "drawn", [])
    same = next((i for i, (a, b) in enumerate(zip(before, drawn)) if a != b), min(len(before), len(drawn)))
    if same == len(before) == len(drawn):
        return False
    gone = list(box)[same:]
    for widget in gone:
        box.remove(widget)
    for cell in drawn[same:]:
        box.append(build(cell, again))
    box.drawn = drawn
    return same > 0


class Rise(Adw.Bin):
    """Its child comes up from below into its place: only drawn somewhere else, nothing is laid out again. Without animations in the
    phone's settings it is there at once."""
    down, floor = 0, None

    def go(self, distance):
        def move(value, *_):
            self.down = value
            self.queue_draw()
        self.motion = Adw.TimedAnimation(widget=self, value_from=distance, value_to=0, duration=260, easing=Adw.Easing.EASE_OUT_CUBIC,
                                         target=Adw.CallbackAnimationTarget.new(move))
        self.motion.play()

    def do_snapshot(self, snapshot):
        if self.floor:                                    # its place is known only now
            _ok, spot = self.compute_point(self.floor, Graphene.Point())
            self.down, self.floor = max(0, self.floor.get_height() - spot.y), None
            GLib.idle_add(self.go, self.down)
        snapshot.translate(Graphene.Point().init(0, self.down))
        self.snapshot_child(self.get_child(), snapshot)


class Follow(Gtk.ScrolledWindow):
    """Scrolls to the newest message and stays there while the messages get their height: they have none yet when they are
    added, nor while the window is hidden. The owner scrolling up lets go of it."""
    def __init__(self, child):
        self.rise, self.smooth = Rise(child=child), False
        super().__init__(child=self.rise, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.held, self.number, adj = True, None, self.get_vadjustment()
        adj.connect("changed", lambda _a: GLib.idle_add(self.settle, priority=GLib.PRIORITY_HIGH_IDLE))
        adj.connect("value-changed", self.moved)
        self.connect("map", lambda _w: self.to_bottom())             # it comes into sight: at the newest message

    def moved(self, adj):
        self.held = adj.get_value() + adj.get_page_size() >= adj.get_upper() - 2

    def settle(self):
        if self.held:
            adj = self.get_vadjustment()
            before = adj.get_value()
            adj.set_value(adj.get_upper())
            if self.smooth and 0 < adj.get_value() - before < 400:
                self.rise.go(adj.get_value() - before)
                self.smooth = False
        return False

    def went_on(self):
        """Something was added at the end: it slides up, if the newest message was in sight."""
        self.smooth = self.held
        GLib.timeout_add(100, lambda: setattr(self, "smooth", False))

    def lift(self, box):
        """The newest one, sent just now: with few messages nothing scrolls, so it comes up from the box where it was typed by itself."""
        adj, newest = self.get_vadjustment(), box.get_last_child()
        if self.get_mapped() and adj.get_upper() <= adj.get_page_size():
            box.remove(newest)
            wrap = Rise(child=newest)
            wrap.floor = self
            box.append(wrap)

    def turn_to(self, number):
        """Another conversation starts at its newest message; in the same one whoever reads further up stays there."""
        if number != self.number:
            self.number = number
            self.held = True
        self.settle()

    def to_bottom(self):
        self.held = True
        self.settle()


def since_text(since):
    s = int(time.time() - since)
    return f"{s // 60}:{s % 60:02d}"
