"""Desktop notifications you can tap (org.freedesktop.Notifications). `notify` in the settings: yes, nothing (off), or
a command of your own with {text}."""
import subprocess
from gi.repository import Gio, GLib
from .util import log, command

NAME, PATH = "org.freedesktop.Notifications", "/org/freedesktop/Notifications"


class Notices:
    def __init__(self, cfg, tapped, bus=None):
        """tapped(number, token): the owner tapped a notification about this number."""
        self.cfg, self.tapped, self.bus, self.about = cfg, tapped, bus, {}
        self.token, self.ringing = None, None                  # the last tap's pass to the front; the call on show: [id, actions]
        if self.bus is None and cfg["notify"].strip() == "yes":
            try:
                self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            except GLib.Error as e:
                log(f"no notifications: {e.message}")
        if self.bus:
            self.bus.signal_subscribe(None, NAME, "ActionInvoked", PATH, None, Gio.DBusSignalFlags.NONE, self._action)
            self.bus.signal_subscribe(None, NAME, "ActivationToken", PATH, None, Gio.DBusSignalFlags.NONE, self._token)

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

    def ring(self, who, actions):
        """A call rings and the desktop has no screen of its own for it: a notification that stays, also on a lock screen that
        shows them. actions: {"answer" | "decline" | "default": what to do (token)}. False: notifications are off."""
        if self.ringing or not self.bus or self.cfg["notify"].strip() != "yes":
            return bool(self.ringing)
        this = self.ringing = [None, actions]

        def shown(bus, result):
            try:
                this[0] = bus.call_finish(result).unpack()[0]
            except GLib.Error as e:
                return log(f"could not show the call: {e.message}")
            if self.ringing is not this:                      # it stopped meanwhile
                self._close(this[0])
        hints = {"desktop-entry": GLib.Variant("s", "doorman"), "category": GLib.Variant("s", "call.incoming"),
                 "urgency": GLib.Variant("y", 2)}
        args = ("Doorman", 0, "call-start", "Incoming call", GLib.markup_escape_text(who),
                ["default", "Open", "answer", "Answer", "decline", "Decline"], hints, 0)
        self.bus.call(NAME, PATH, NAME, "Notify", GLib.Variant("(susssasa{sv}i)", args), GLib.VariantType("(u)"),
                      Gio.DBusCallFlags.NONE, 5000, None, shown)
        return True

    def quiet(self):
        """It rings no more."""
        this, self.ringing = self.ringing, None
        if this and this[0] is not None:
            self._close(this[0])

    def _close(self, which):
        self.bus.call(NAME, PATH, NAME, "CloseNotification", GLib.Variant("(u)", (which,)), None, Gio.DBusCallFlags.NONE, 5000, None, None)

    def _token(self, _b, _s, _p, _i, _n, args):
        self.token = args.unpack()

    def _action(self, _b, _s, _p, _i, _n, args):
        which, action = args.unpack()
        token = self.token[1] if self.token and self.token[0] == which else None
        self.token = None
        if self.ringing and which == self.ringing[0]:
            self.ringing[1].get(action, self.ringing[1]["default"])(token)
        elif which in self.about:
            self.tapped(self.about.pop(which), token)
