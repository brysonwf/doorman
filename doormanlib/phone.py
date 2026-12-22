"""The phone itself, for the window: calls on the modem as they are, and dialing, answering, hanging up, keys, mute.
Everything goes to ModemManager without waiting; `changed` runs after every change."""
import time
from gi.repository import Gio, GLib
from .modem import CALL, INCOMING, MM, RINGING_IN, TERMINATED, VOICE

ACTIVE, WAITING = 4, 6                                                    # MMCallState
WORDS = {0: "Calling...", 1: "Calling...", 2: "Ringing...", 3: "Calls you", 4: "On the call", 5: "On hold", 6: "Waiting"}
AUDIO = "org.mobian_project.CallAudio"                        # callaudiod: earpiece and microphone for a call


class Phone:
    def __init__(self, changed, bus=None, session=None):
        self.changed, self.calls, self.modem, self.muted, self.problem = changed, {}, None, False, None
        self.loud, self.own, self.found, self.waiting = False, None, False, []
        try:
            self.bus = bus or Gio.bus_get_sync(Gio.BusType.SYSTEM)
            self.session = session or Gio.bus_get_sync(Gio.BusType.SESSION)
        except GLib.Error:
            self.bus = self.session = None                    # no system bus (tests): a phone without a modem
            return
        for interface, signal, fn in ((VOICE, "CallAdded", lambda path, *a: self._look(a[0])),
                                      (VOICE, "CallDeleted", lambda path, *a: self._gone(a[0])),
                                      (CALL, "StateChanged", lambda path, *a: self._state(path, a[1]))):
            self.bus.signal_subscribe(None, interface, signal, None, None, Gio.DBusSignalFlags.NONE,
                                      lambda _b, _s, path, _i, _n, args, fn=fn: fn(path, *args.unpack()))
        self._call("/org/freedesktop/ModemManager1", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None,
                   self._found, asked=False)

    def _call(self, path, interface, method, args, then=None, asked=True):
        def got(bus, result):
            try:
                out = bus.call_finish(result).unpack()
            except GLib.Error as e:
                if asked:                                     # only what the owner asked for is worth a message
                    self.problem = e.message
                return self.changed()
            if then:
                then(*out)
        self.bus.call(MM, path, interface, method, args, None, Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 30000, None, got)

    def _found(self, objects):
        for path, kinds in objects.items():
            self.own = next(iter(kinds.get(MM + ".Modem", {}).get("OwnNumbers", [])), self.own)
            if VOICE in kinds:
                self.modem = path
                for call in kinds[VOICE].get("Calls", []):
                    self._look(call)
        self.found = True
        while self.waiting:
            self.waiting.pop(0)()
        self.changed()

    def _look(self, path):
        self._call(path, "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (CALL,)), lambda p: self._known(path, p),
                   asked=False)

    def _known(self, path, p):
        self.calls[path] = {"number": p.get("Number", ""), "outgoing": p.get("Direction") != INCOMING, "since": time.time()}
        self._state(path, p.get("State", 0))

    def _state(self, path, state):
        if path not in self.calls:
            return
        if state == TERMINATED:
            return self._gone(path)
        call = self.calls[path]
        if state == ACTIVE and call.get("state") != ACTIVE:
            call["since"] = time.time()
        call["state"] = state
        self.changed()

    def _gone(self, path):
        if self.calls.pop(path, None) and not self.calls:
            self.audio(False)
        self.changed()

    def current(self):
        """(path, call) to show: the one that is on, else the newest."""
        on = [(p, c) for p, c in self.calls.items() if "state" in c]
        return next((x for x in on if x[1]["state"] == ACTIVE), on[-1] if on else (None, None))

    def other(self, path):
        """A second call: (path, call), or (None, None)."""
        return next(((p, c) for p, c in self.calls.items() if p != path and "state" in c), (None, None))

    def when_ready(self, then):
        """Once the modem is known, which takes a moment after the start."""
        if self.modem or self.found:
            return then()
        self.waiting.append(then)

    def dial(self, number):
        self.problem = None if self.modem else "No phone modem"
        if self.problem:
            return self.changed()
        args = GLib.Variant("(a{sv})", ({"number": GLib.Variant("s", number)},))
        self._call(self.modem, VOICE, "CreateCall", args, lambda path: self._call(path, CALL, "Start", None))

    def answer(self, path):
        """During a call: that one waits meanwhile."""
        busy = any(c.get("state") == ACTIVE for p, c in self.calls.items() if p != path)
        self.swap() if busy else self._call(path, CALL, "Accept", None)

    def swap(self):
        """The other call becomes the one you talk to; this one is put on hold."""
        self._call(self.modem, VOICE, "HoldAndAccept", None)

    def hang_up(self, path):
        self._call(path, CALL, "Hangup", None)

    def key(self, path, key):
        self._call(path, CALL, "SendDtmf", GLib.Variant("(s)", (key,)))

    def audio(self, on):
        """The earpiece and the microphone go to the call, or back."""
        self.muted = self.loud = False
        self._audio("SelectMode", GLib.Variant("(u)", (int(on),)))

    def mute(self, on):
        self.muted = on
        self._audio("MuteMic", GLib.Variant("(b)", (on,)))

    def speaker(self, on):
        self.loud = on
        self._audio("EnableSpeaker", GLib.Variant("(b)", (on,)))

    def _audio(self, method, args):
        if self.session:                                      # no callaudiod: nothing to switch, and nobody to tell
            self.session.call(AUDIO, "/org/mobian_project/CallAudio", AUDIO, method, args, None, Gio.DBusCallFlags.NONE,
                              5000, None, None)


__all__ = ["Phone", "WORDS", "ACTIVE", "RINGING_IN"]
