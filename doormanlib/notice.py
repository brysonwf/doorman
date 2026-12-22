"""Desktop notifications you can tap (org.freedesktop.Notifications). `notify` in the settings: yes, nothing (off), or
a command of your own with {text}."""
import subprocess
from gi.repository import Gio, GLib
from .util import log, command

NAME, PATH = "org.freedesktop.Notifications", "/org/freedesktop/Notifications"


class Notices:
    def __init__(self, cfg, tapped, bus=None):
        """tapped(number): the owner tapped a notification about this number."""
        self.cfg, self.tapped, self.bus, self.about = cfg, tapped, bus, {}
        if self.bus is None and cfg["notify"].strip() == "yes":
            try:
                self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            except GLib.Error as e:
                log(f"no notifications: {e.message}")
        if self.bus:
            self.bus.signal_subscribe(None, NAME, "ActionInvoked", PATH, None, Gio.DBusSignalFlags.NONE, self._action)

    def show(self, text, number=None, title="Doorman", feedback=""):
        how = self.cfg["notify"].strip()
        if how and how != "yes":
            try:
                subprocess.Popen(command(how, text=text), stdin=subprocess.DEVNULL)
            except OSError as e:
                log(f"notify failed: {e}")
        elif how and self.bus:
            hints = {"desktop-entry": GLib.Variant("s", "doorman"), "category": GLib.Variant("s", feedback or "im.received")}
            args = ("Doorman", 0, "call-start", title, GLib.markup_escape_text(text), ["default", "Open"], hints, -1)
            self.bus.call(NAME, PATH, NAME, "Notify", GLib.Variant("(susssasa{sv}i)", args), GLib.VariantType("(u)"),
                          Gio.DBusCallFlags.NONE, 5000, None, self._shown, number)

    def _shown(self, bus, result, number):
        try:
            self.about[bus.call_finish(result).unpack()[0]] = number
        except GLib.Error as e:
            log(f"notification failed: {e.message}")

    def _action(self, _b, _s, _p, _i, _n, args):
        which = args.unpack()[0]
        if which in self.about:
            self.tapped(self.about.pop(which))
