"""Texts (SMS) into the same history as calls (the window shows both in one list, by time).
texts.log (in the messages folder): one tab-separated line per text: time, direction (in/out), number, text.
Doorman only reads them (ModemManager's Messaging: Added); the phone's messaging app still owns them."""
import os
from datetime import datetime
from gi.repository import Gio, GLib
from .util import log

MM = "org.freedesktop.ModemManager1"
MESSAGING, SMS = MM + ".Modem.Messaging", MM + ".Sms"
RECEIVED, SENT = 3, 5          # MMSmsState: received (complete), sent


def write(messages, direction, number, text, when=None):
    when = (when or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    fields = [when, direction, number, " ".join(str(text).split())]
    with open(os.path.join(messages, "texts.log"), "a") as f:
        f.write("\t".join(fields) + "\n")


class Watcher:
    def __init__(self, bus, messages):
        self.bus, self.messages, self.done = bus, messages, set()
        bus.signal_subscribe(None, MESSAGING, "Added", None, None, Gio.DBusSignalFlags.NONE, self._added)

    def _props(self, path):
        r = self.bus.call_sync(MM, path, "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (SMS,)),
                               GLib.VariantType("(a{sv})"), Gio.DBusCallFlags.NONE, 5000, None)
        return r.unpack()[0]

    def _added(self, _c, _s, _p, _i, _n, params):
        path, received = params.unpack()
        tries = [10]                          # a long text arrives in parts: wait until it is complete (~10 s)

        def check():
            try:
                p = self._props(path)
            except GLib.Error:
                return False                  # gone (the messaging app took it before it was complete)
            state = p.get("State", 0)
            if state not in (RECEIVED, SENT):
                tries[0] -= 1
                return tries[0] > 0
            if path not in self.done:
                self.done.add(path)
                write(self.messages, "in" if received else "out", p.get("Number", ""), p.get("Text", ""))
                log(f"text {'from' if received else 'to'} {p.get('Number', '')}")
            return False
        if check():
            GLib.timeout_add_seconds(1, check)
