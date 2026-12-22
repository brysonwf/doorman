"""The Keypad page: a number typed on big keys, then call it or write to it."""
from gi.repository import Gtk
from . import callbar, history, texts


class Dialpad(Gtk.Box):
    def __init__(self, people, call, write):
        """call(number) and write(number): what the two buttons under the keys do."""
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14, valign=Gtk.Align.END, halign=Gtk.Align.CENTER,
                         margin_top=12, margin_bottom=20)
        self.people, self.typed = people, ""
        self.number = Gtk.Label(css_classes=["dialed"], ellipsize=1)           # the last digits stay in sight
        self.name = Gtk.Label(css_classes=["dim-label"], ellipsize=3)
        keys = callbar.keypad(self.press)
        keys.add_css_class("dialpad")
        self.write = self._button("mail-message-new-symbolic", "Send a message", "key", lambda: write(self.typed))
        self.call = self._button("call-start-symbolic", "Call", "pickup", lambda: call(self.typed))
        self.back = self._button("edit-clear-symbolic", "Delete the last digit", "key", lambda: self.show_typed(self.typed[:-1]))
        hold = Gtk.GestureLongPress()
        hold.connect("pressed", lambda *_: self.show_typed(""))
        self.back.add_controller(hold)
        under = Gtk.Box(homogeneous=True, spacing=8, css_classes=["dialpad"])
        for button in (self.write, self.call, self.back):
            under.append(button)
        for child in (self.number, self.name, keys, under):
            self.append(child)
        typing = Gtk.EventControllerKey()                                      # a real keyboard types here too
        typing.connect("key-pressed", self._key)
        self.add_controller(typing)
        self.show_typed("")

    @staticmethod
    def _button(icon, hint, kind, clicked):
        button = Gtk.Button(icon_name=icon, tooltip_text=hint, css_classes=["circular", "key", kind], halign=Gtk.Align.CENTER)
        button.connect("clicked", lambda _b: clicked())
        return button

    def _key(self, _controller, value, _code, _state):
        letter = chr(value) if value < 128 else ""
        if letter and letter in callbar.KEYS + "+":
            self.press(letter)
            return True
        if value == 0xff08:                                                    # Backspace
            self.show_typed(self.typed[:-1])
            return True
        return False

    def press(self, key):
        self.show_typed(self.typed + key)

    def show_typed(self, typed):
        self.typed = typed
        known = history.pretty(texts.dialable(typed)) if typed else ""
        self.number.set_text(known if len(typed) >= 10 and typed.isdigit() else typed or " ")
        self.name.set_text(self.people.name(known) if typed and self.people.named(known) else " ")
        for button in (self.write, self.call, self.back):
            button.set_sensitive(bool(typed))
