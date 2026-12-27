"""What a phone's shell does at a call, for a desktop that does not do it (KDE Plasma): the call on the lock screen, the volume and
power keys that silence a ring, a dark screen at the ear. All by what Plasma offers to any program; elsewhere these calls find nobody.
callapp uses it only while no shell reads org.gnome.Calls."""
import glob, os
from gi.repository import Gio, GLib
from .util import log

CARD = os.environ.get("DOORMAN_CALLCARD", "/usr/lib/doorman/doorman-callcard")
NOT_ALLOWED = 3                                              # its exit code
SAVER = ("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver")
POWER = ("org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement", "org.kde.Solid.PowerManagement")
KEYS, COMPONENT = "org.kde.kglobalaccel", "org.kde.kglobalaccel.Component"
OFF = "Turn Off Screen"                                      # Plasma's name for it; on a phone the power key does it
QUIETING = {OFF, "PowerOff", "increase_volume", "decrease_volume", "increase_volume_small", "decrease_volume_small", "mute"}
SENSOR = ("net.hadess.SensorProxy", "/net/hadess/SensorProxy", "net.hadess.SensorProxy")
AUDIO, PROPS = "org.mobian_project.CallAudio", "org.freedesktop.DBus.Properties"


def monitor():
    """A monitor is plugged in: "Turn Off Screen" would darken that too."""
    for status in glob.glob("/sys/class/drm/card*-*/status"):
        if "-DSI-" not in status and "-eDP-" not in status and "Writeback" not in status:
            with open(status, encoding="ascii") as f:
                if f.read().strip() == "connected":
                    return True
    return False


class StandIn:
    def __init__(self, bus, notices, do, show, system=None):
        """do(path, "Accept" | "Hangup" | "Silence"); show(token=...): the window; system: the system bus."""
        self.bus, self.notices, self.do, self.show = bus, notices, do, show
        self.now = (None, None)                               # the ringing and the active call: (path, name, number)
        self.locked, self.card, self.ear = False, None, None
        bus.signal_subscribe(None, SAVER[2], "ActiveChanged", None, None, Gio.DBusSignalFlags.NONE,
                             lambda *a: self._lock(a[5].unpack()[0]))
        bus.signal_subscribe(None, COMPONENT, "globalShortcutPressed", None, None, Gio.DBusSignalFlags.NONE, self._key)
        self.system = system

    def update(self, ringing, active):
        before, self.now = self.now, (ringing, active)
        if before == self.now:
            return
        if (ringing or active) and before == (None, None):    # who knows since when it is locked
            self.bus.call(*SAVER, "GetActive", None, GLib.VariantType("(b)"), Gio.DBusCallFlags.NO_AUTO_START, 1000, None, self._asked)
        else:
            self._draw()
        self._listen(active is not None)

    def _asked(self, bus, result):
        try:
            self.locked = bus.call_finish(result).unpack()[0]
        except GLib.Error:                                    # no such desktop
            pass
        self._draw()

    def _lock(self, on):
        if on != self.locked:
            self.locked = on
            self._draw()

    # ---- the call on show ----
    def _draw(self):
        ringing, active = self.now
        call = ringing or active
        if self.card and (self.card.path != (call and call[0]) or not self.locked):
            self.card.close()
            self.card = None
        if call and self.locked and not self.card and os.access(CARD, os.X_OK):
            self.card = Card(call, not ringing, self._pressed, self._no_card)
        elif self.card and active and not ringing:
            self.card.active()
        if ringing and not (self.card and self.card.works):
            path = ringing[0]

            def answer(token):
                self.do(path, "Accept")
                self.show(token=token)
            self.notices.ring(ringing[1] or ringing[2], {"answer": answer, "decline": lambda _t: self.do(path, "Hangup"),
                                                         "default": lambda token: self.show(token=token)})
        else:
            self.notices.quiet()

    def _pressed(self, card, word):
        if card is self.card:                                 # not a button of a call that has gone
            what = {"answer": "Accept", "decline": "Hangup", "hangup": "Hangup", "silence": "Silence"}.get(word)
            if what:
                self.do(card.path, what)

    def _no_card(self, card, refused):
        """It ended by itself: the desktop does not let it show, or its screen went (a monitor unplugged, the phone opened or closed)."""
        if card is not self.card:
            return
        if refused:
            card.works = False
            self._draw()
        else:
            GLib.timeout_add(500, self._again, card)

    def _again(self, card):
        if card is self.card:                                 # the call is still there
            self.card = None
            self._draw()
        return False

    # ---- the keys ----
    def _key(self, _b, _s, _p, _i, _n, args):
        _component, key, _time = args.unpack()
        if self.now[0] and key in QUIETING:
            self.do(self.now[0][0], "Silence")

    # ---- at the ear ----
    def _listen(self, on):
        if on == bool(self.ear):
            return
        if on:
            try:
                self.system = self.system or Gio.bus_get_sync(Gio.BusType.SYSTEM)
            except GLib.Error as e:
                return log(f"no system bus, so no ear sensor: {e.message}")
            self.ear = {"dark": False, "sub": self.system.signal_subscribe(SENSOR[0], PROPS, "PropertiesChanged", SENSOR[1], None,
                                                                           Gio.DBusSignalFlags.NONE, self._sensed)}
            self.system.call(*SENSOR, "ClaimProximity", None, None, Gio.DBusCallFlags.NONE, 5000, None, self._claimed)
        else:
            ear, self.ear = self.ear, None
            self.system.signal_unsubscribe(ear["sub"])
            self.system.call(*SENSOR, "ReleaseProximity", None, None, Gio.DBusCallFlags.NO_AUTO_START, 5000, None, None)
            if ear["dark"]:
                self.light()

    def _claimed(self, bus, result):
        try:
            bus.call_finish(result)
        except GLib.Error as e:
            log(f"no ear sensor: {e.message}")

    def _sensed(self, _b, _s, _p, _i, _n, args):
        near = args.unpack()[1].get("ProximityNear")
        if near is None or not self.ear or near == self.ear["dark"]:
            return
        if not near:
            self.ear["dark"] = False
            self.light()
        elif not monitor() and not self._loud():
            self.ear["dark"] = True
            self.bus.call(KEYS, "/component/org_kde_powerdevil", COMPONENT, "invokeShortcut", GLib.Variant("(s)", (OFF,)), None,
                          Gio.DBusCallFlags.NO_AUTO_START, 3000, None, None)

    def _loud(self):
        """On the speaker the phone is not at the ear."""
        try:
            return self.bus.call_sync(AUDIO, "/org/mobian_project/CallAudio", PROPS, "Get", GLib.Variant("(ss)", (AUDIO, "SpeakerState")),
                                      None, Gio.DBusCallFlags.NO_AUTO_START, 500, None).unpack()[0] == 1
        except GLib.Error:
            return False

    def light(self):
        """A dark screen lights: the freedesktop way, and what KDE's own dialer calls."""
        for where, method in ((SAVER, "SimulateUserActivity"), (POWER, "wakeup")):
            self.bus.call(*where, method, None, None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None, None)


class Card:
    """doorman-callcard, the program over the lock screen."""
    def __init__(self, call, active, pressed, ended):
        self.path, name, number = call
        self.works, self.told, self.pressed, self.ended = True, active, pressed, ended
        flags = Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE
        try:
            self.program = Gio.Subprocess.new([CARD, name or number, number if name else ""] + (["--active"] if active else []), flags)
        except GLib.Error as e:
            log(f"no call card: {e.message}")
            self.works, self.program = False, None
            return
        self.words = Gio.DataInputStream.new(self.program.get_stdout_pipe())
        self._read()

    def _read(self):
        self.words.read_line_async(GLib.PRIORITY_DEFAULT, None, self._heard)

    def _heard(self, stream, result):
        try:
            line, _length = stream.read_line_finish_utf8(result)
        except GLib.Error:
            line = None
        if line is None:
            return self.program.wait_async(None, self._gone)
        self.pressed(self, line)
        self._read()

    def _gone(self, program, _result):
        self.ended(self, program.get_if_exited() and program.get_exit_status() == NOT_ALLOWED)

    def active(self):
        if self.program and not self.told:
            self.told = True
            try:
                self.program.get_stdin_pipe().write_all(b"active\n", None)
            except GLib.Error:                                # it has just gone
                pass

    def close(self):
        if self.program:
            try:
                self.program.get_stdin_pipe().close(None)     # it ends by itself
            except GLib.Error:
                pass
