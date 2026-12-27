"""One window, on the screen in use. A window left open on the phone's own screen would otherwise get the call while a
monitor has its own desktop, or the other way round: it closes, and the new one takes over."""
import os, sys, time
from gi.repository import Gdk, Gio, GLib

NOTE = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "doorman-window-screen")


def owned(bus, name):
    return bus.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", (name,)),
                         None, Gio.DBusCallFlags.NONE, 1000, None).unpack()[0]


def again():
    os.execv(sys.executable, [sys.executable, *sys.argv])


def stand_by(app):
    """Behind a window that is open already: wait until it has gone, then be the one that is ready."""
    Gio.bus_watch_name_on_connection(app.get_dbus_connection(), app.get_application_id(), Gio.BusNameWatcherFlags.NONE,
                                     None, lambda *_: again())
    GLib.MainLoop().run()


def take_over(app, background=False):
    """Before app.run(). Starts this program again once a window on another screen has gone. In the background it sends no
    window away: the owner may be looking at it."""
    display = Gdk.Display.get_default()
    here = display.get_name() if display else ""
    leave = Gio.SimpleAction.new("leave", None)
    leave.connect("activate", lambda *_: app.quit())
    app.add_action(leave)
    app.register()
    if not app.get_is_remote():
        with open(NOTE, "w", encoding="utf-8") as f:
            f.write(here)
        return
    if background:
        stand_by(app)
    try:
        with open(NOTE, encoding="utf-8") as f:
            there = f.read()
    except OSError:
        return
    if there == here:
        return
    app.activate_action("leave", None)
    bus, name, until = app.get_dbus_connection(), app.get_application_id(), time.time() + 2
    while time.time() < until:
        if not owned(bus, name):
            again()
        time.sleep(.05)
