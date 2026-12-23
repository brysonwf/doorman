"""Cell calls through ModemManager (system D-Bus). Sounds go to/from the call with the `play` / `record` commands."""
import os, subprocess, time
from gi.repository import Gio, GLib
from . import calllog, loud
from .util import log, command, stop_procs

MM = "org.freedesktop.ModemManager1"
VOICE, CALL = MM + ".Modem.Voice", MM + ".Call"
FOLDER = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
RINGING_IN, ACTIVE, TERMINATED, INCOMING = 3, 4, 7, 1          # MMCallState / MMCallDirection


class ModemLine:
    name = "modem"

    def __init__(self, screener, cfg, bus):
        self.s, self.cfg, self.bus, self.procs, self.mine = screener, cfg, bus, {}, {}
        sub = lambda iface, sig, fn: bus.signal_subscribe(None, iface, sig, None, None, Gio.DBusSignalFlags.NONE, fn)
        sub(VOICE, "CallAdded", self._added)
        sub(CALL, "StateChanged", self._state)
        sub(CALL, "DtmfReceived", lambda _c, _s, path, _i, _n, p: self.s.key(path, p.unpack()[0]))

    def _prop(self, path, name):
        r = self.bus.call_sync(MM, path, "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (CALL, name)),
                               GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 5000, None)
        return r.unpack()[0]

    def _method(self, path, name):
        try:
            self.bus.call_sync(MM, path, CALL, name, None, None, Gio.DBusCallFlags.NONE, 10000, None)
            return True
        except GLib.Error as e:
            log(f"modem {name} failed: {e.message}")
            return False

    def _added(self, _c, _s, _p, _i, _n, params):
        path = params.unpack()[0]
        try:
            if self._prop(path, "Direction") != INCOMING:        # one you make: only written down
                self.mine[path] = {"line": self, "number": self._prop(path, "Number")}
            elif self._prop(path, "State") == RINGING_IN:
                self.s.incoming(self, path, self._prop(path, "Number"))
        except GLib.Error as e:
            log(f"modem: could not read call {path}: {e.message}")

    def _state(self, _c, _s, path, _i, _n, params):
        state = params.unpack()[1]
        if state == ACTIVE and path in self.mine:
            self.mine[path]["since"] = time.time()
        if state == ACTIVE:
            self.s.talking(path)
        if state == TERMINATED:
            c = self.mine.pop(path, None)
            if c:
                took = f"you called ({time.time() - c['since']:.0f} s)" if "since" in c else "you called, no answer"
                calllog.write(self.s.messages, c, took)
            self.s.ended(path)

    # ---- line API ----
    def ringing(self, cid):
        try:
            return self._prop(cid, "State") == RINGING_IN
        except GLib.Error:
            return False

    def accept(self, cid):
        return self._method(cid, "Accept")

    def hangup(self, cid):
        self._method(cid, "Hangup")

    def _spawn(self, cid, argv, done=None):
        p = subprocess.Popen(argv, stdin=subprocess.DEVNULL)
        self.procs.setdefault(cid, []).append(p)
        if done:
            GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid, lambda *_: done())

    def say(self, cid, path, done):
        """Your typed reply, while the caller is being recorded."""
        def said():
            new = os.path.join(FOLDER, "doorman-loud-" + os.path.basename(path))
            if os.path.exists(new):
                os.remove(new)
            done()
        self.play(cid, path, said, self.cfg["say"].strip() or self.cfg["play"])

    def play(self, cid, path, done, how=None):
        how = how or self.cfg["play"]
        if "{file}" in how and not os.path.exists(path):
            log(f"no sound at {path}; skipping it")
            return GLib.idle_add(lambda: done() and False)
        self._spawn(cid, command(how, file=loud.copy(path, FOLDER)), done)

    def record(self, cid, path):
        self._spawn(cid, command(self.cfg["record"], file=path))

    def stop(self, cid):
        stop_procs(self.procs.pop(cid, []))

    def take(self, cid):
        pass                      # the call is already on this phone: you talk in the phone app
