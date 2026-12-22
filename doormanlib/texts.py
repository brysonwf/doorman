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


def is_machine(text):
    """The carrier's own messages to the phone's voicemail program (visual voicemail): never for a person, and they
    carry the mailbox's sign-in."""
    return str(text).lstrip().startswith("//VVM:")


def write(messages, direction, number, text, when=None):
    when = (when or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    fields = [when, direction, number, " ".join(str(text).split())]
    with open(os.path.join(messages, "texts.log"), "a") as f:
        f.write("\t".join(fields) + "\n")


class Watcher:
    def __init__(self, bus, messages, arrived=None):
        self.bus, self.messages, self.done, self.arrived = bus, messages, set(), arrived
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
                if is_machine(p.get("Text", "")):
                    return False
                write(self.messages, "in" if received else "out", p.get("Number", ""), p.get("Text", ""))
                log(f"text {'from' if received else 'to'} {p.get('Number', '')}")
                if received and self.arrived:
                    self.arrived(p.get("Number", ""), p.get("Text", ""))
            return False
        if check():
            GLib.timeout_add_seconds(1, check)


def dialable(number):
    """(555) 555-0142 -> +15555550142; another country's number or a short code: its digits as they are."""
    digits = "".join(ch for ch in number if ch.isdigit() or ch == "+")
    return "+1" + digits if len(digits) == 10 and digits.isdigit() else digits


def send(number, text, done):
    """Sends a text through the modem without waiting; then done(None), or done(what went wrong)."""
    def call(path, interface, method, args, reply, then, wait=60000):
        def got(bus, result):
            try:
                out = bus.call_finish(result).unpack()
            except GLib.Error as e:
                return done(e.message)
            then(bus, *out)
        bus.call(MM, path, interface, method, args, GLib.VariantType(reply) if reply else None,
                 Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, wait, None, got)

    def modems(_bus, objects):
        modem = next((p for p, kinds in objects.items() if MESSAGING in kinds), None)
        if not modem:
            return done("No phone modem")
        sms = {"number": GLib.Variant("s", dialable(number)), "text": GLib.Variant("s", text)}
        call(modem, MESSAGING, "Create", GLib.Variant("(a{sv})", (sms,)), "(o)", made)

    def made(_bus, path):
        call(path, SMS, "Send", None, None, lambda *_: done(None))

    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
    except GLib.Error as e:
        return done(e.message)
    call("/org/freedesktop/ModemManager1", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None,
         "(a{oa{sa{sv}}})", modems, 10000)
