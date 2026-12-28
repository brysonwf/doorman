"""A window that a call opened, not you, goes away again after the call, so that only the tray icon is left. Touch it or type in it,
and it is yours: then it stays."""
from gi.repository import GLib, Gtk

LINGER = 5000    # ms after the call: time to read the last words


class Visit:
    def __init__(self, window):
        self.window, self.on = window, False
        click, key = Gtk.GestureClick(button=0), Gtk.EventControllerKey()
        for controller, signal in ((click, "pressed"), (key, "key-pressed")):
            controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
            controller.connect(signal, self.stay)
            window.add_controller(controller)

    def begin(self, was_open):
        """The window comes up for a call. One that was open already stays."""
        self.on = self.on or not was_open
        self.over()                                   # the caller may have gone already

    def stay(self, *_a):
        self.on = False
        return False

    def over(self):
        GLib.timeout_add(LINGER, self._leave)

    def _leave(self):
        if self.on and not self.window.calling:
            self.window.close()
        return False
