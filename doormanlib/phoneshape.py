"""The window rule shared by these Linux phone apps: also on a big monitor a window is a phone, 420 x 840, one column, and has
no minimize, maximize or close button. Its icon on the dock opens it, and closes it when it is already in front; Ctrl+W and Alt+F4
close it too. On a phone's own screen the phone decides the size. Same file in each app.
Use: phoneshape.header() for every header bar, phoneshape.shape(window) once, phoneshape.again(window) when the app is started
while it runs."""
import os
import time
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk

WIDE, TALL = 420, 840
DOUBLE = 1.5            # seconds: a double click on the icon opens the window once, it does not close it again
# An X11 desktop (MATE), not a phone's own screen
DESKTOP = bool(os.environ.get("DISPLAY")) and not os.environ.get("WAYLAND_DISPLAY")


def header(**more):
    return Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False, **more)


def shape(window):
    keys = Gtk.ShortcutController(scope=Gtk.ShortcutScope.GLOBAL)
    keys.add_shortcut(Gtk.Shortcut.new(Gtk.ShortcutTrigger.parse_string("<Control>w"),
                                       Gtk.CallbackAction.new(lambda *_: window.close() or True)))
    window.add_controller(keys)
    window.connect("map", lambda w: setattr(w, "shown_at", time.monotonic()))
    if DESKTOP:
        screens = Gdk.Display.get_default().get_monitors()
        tall = min(TALL, min((m.get_geometry().height for m in screens), default=TALL + 60) - 60)
        window.set_default_size(WIDE, tall)
        window.set_size_request(WIDE, tall)
        window.set_resizable(False)


def again(window):
    """The icon was clicked, or the app started, while it runs: to the front, or away when it is there already"""
    if DESKTOP and window.is_active() and time.monotonic() - getattr(window, "shown_at", 0) > DOUBLE:
        window.close()
    else:
        window.present()
