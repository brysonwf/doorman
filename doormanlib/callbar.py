"""The bar for a call that is yours: answer, mute, keypad, hang up. (While Doorman has the caller: its Pick up button.)"""
from gi.repository import Gtk
from . import ownerscall

KEYS = "123456789*0#"


def keypad(pressed):
    grid = Gtk.Grid(row_spacing=8, column_spacing=8, row_homogeneous=True, column_homogeneous=True)
    for i, key in enumerate(KEYS):
        button = Gtk.Button(label=key, css_classes=["circular", "key"])
        button.connect("clicked", lambda _b, k=key: pressed(k))
        grid.attach(button, i % 3, i // 3, 1, 1)
    return grid


class CallBar(Gtk.Revealer):
    def __init__(self, phone, name):
        super().__init__(transition_type=Gtk.RevealerTransitionType.SLIDE_UP)
        self.phone, self.name, self.path, self.sounding = phone, name, None, None
        self.words = Gtk.Label(css_classes=["heading"], wrap=True)
        self.answer = self._button("call-start-symbolic", "Answer", "pickup", lambda *_: phone.answer(self.path))
        self.mute = Gtk.ToggleButton(icon_name="microphone-disabled-symbolic", tooltip_text="Mute", css_classes=["circular", "key"])
        self.mute.connect("toggled", lambda b: b.get_active() != phone.muted and phone.mute(b.get_active()))
        pad = Gtk.Popover(child=keypad(lambda k: phone.key(self.path, k)))
        self.keys = Gtk.MenuButton(icon_name="input-dialpad-symbolic", tooltip_text="Keypad", popover=pad, css_classes=["circular", "key"])
        self.end = self._button("call-stop-symbolic", "Hang up", "hangup", lambda *_: phone.hang_up(self.path))
        self.loud = Gtk.ToggleButton(icon_name="audio-volume-high-symbolic", tooltip_text="Speaker", css_classes=["circular", "key"])
        self.loud.connect("toggled", lambda b: b.get_active() != phone.loud and phone.speaker(b.get_active()))
        row = Gtk.Box(spacing=18, halign=Gtk.Align.CENTER)
        for w in (self.answer, self.mute, self.keys, self.loud, self.end):
            row.append(w)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=10, margin_bottom=14)
        box.append(self.words)
        box.append(row)
        self.second, self.second_path = Gtk.Box(spacing=10, css_classes=["second"], margin_start=14, margin_end=14), None
        self.second_words = Gtk.Label(hexpand=True, xalign=0, wrap=True)
        self.swap = Gtk.Button(css_classes=["pill"])
        self.swap.connect("clicked", lambda _b: phone.swap())
        no = Gtk.Button(icon_name="call-stop-symbolic", tooltip_text="Hang up the other call", css_classes=["circular", "hangup"])
        no.connect("clicked", lambda _b: phone.hang_up(self.second_path))
        for w in (self.second_words, self.swap, no):
            self.second.append(w)
        box.append(self.second)
        self.set_child(box)

    @staticmethod
    def _button(icon, hint, kind, clicked):
        button = Gtk.Button(icon_name=icon, tooltip_text=hint, css_classes=["circular", "key", kind])
        button.connect("clicked", clicked)
        return button

    def update(self, held):
        """held: Doorman has a caller. Returns the number of the call shown here, or None."""
        call = ownerscall.view(self.phone, self.name, held)
        self.path = call and call["path"]
        self.set_reveal_child(bool(call))
        self.set_can_target(bool(call))                    # a tap on the bar while it slides away would swallow the next one
        if not call:
            self.sounding = None
            return None
        if call["on"] and self.sounding != self.path:
            self.sounding = self.path
            self.phone.audio(True)
        self.words.set_text(call["words"])
        self.answer.set_visible(call["ringing"])
        for button in (self.mute, self.loud, self.keys):
            button.set_visible(call["on"])
        self.loud.set_active(self.phone.loud)
        self.mute.set_active(self.phone.muted)
        second = call["second"]
        self.second_path = second and second["path"]
        self.second.set_visible(bool(second))
        if second:
            self.second_words.set_text(second["words"])
            self.swap.set_label(second["swap"])
        return call["number"]
