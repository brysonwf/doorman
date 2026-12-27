"""Doorman as the phone's call app: it offers what GNOME Calls offers on the session bus (org.gnome.Calls: one object per
call with State, Accept, Hangup, Silence), so a phone shell's lock screen card, its keys that silence the ringing and its
do-not-disturb work with Doorman. Where no shell asks for that, a notification with Answer and Decline does it.
It also rings, with feedbackd's ringtone and vibration.
A call Doorman is screening is not shown there until the caller pressed 1."""
import subprocess
from gi.repository import Gio, GLib
from . import history
from .util import log, command

NAME, PATH, CALL = "org.gnome.Calls", "/org/gnome/Calls", "org.gnome.Calls.Call"
OM, PROPS = "org.freedesktop.DBus.ObjectManager", "org.freedesktop.DBus.Properties"
ACTIVE, INCOMING = 1, 5
STATES = {0: 0, 1: 3, 2: 4, 3: INCOMING, 4: ACTIVE, 5: 2, 6: 6, 7: 7}          # ModemManager's call state -> Calls'
TYPES = {"Inbound": "b", "State": "u", "Id": "s", "DisplayName": "s", "ImagePath": "s", "Protocol": "s", "CanDtmf": "b",
         "Encrypted": "b", "Hints": "a{sv}"}
XML = f"""<node>
<interface name="{OM}"><method name="GetManagedObjects"><arg type="a{{oa{{sa{{sv}}}}}}" direction="out"/></method>
<signal name="InterfacesAdded"><arg type="o"/><arg type="a{{sa{{sv}}}}"/></signal>
<signal name="InterfacesRemoved"><arg type="o"/><arg type="as"/></signal></interface>
<interface name="{CALL}"><method name="Accept"/><method name="Hangup"/><method name="Silence"/>
<method name="SendDtmf"><arg type="s" direction="in"/></method>
{"".join(f'<property name="{k}" type="{t}" access="read"/>' for k, t in TYPES.items())}</interface></node>"""


class Ringer:
    """feedbackd loops the ringtone until it is told to stop. Its app name is Calls', which is the one the phone's
    ringtone setting and do-not-disturb know."""
    ARGS = ("org.sigxcpu.Feedback", "/org/sigxcpu/Feedback", "org.sigxcpu.Feedback")

    def __init__(self, bus):
        self.bus, self.wanted, self.event, self.asked = bus, False, None, False

    def ring(self, on):
        self.wanted = on
        if on and self.event is None and not self.asked:
            self.asked = True
            self.bus.call(*self.ARGS, "TriggerFeedback", GLib.Variant("(ssa{sv}i)", (NAME, "phone-incoming-call", {}, 0)),
                          GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, 5000, None, self._rings)
        elif not on and self.event is not None:
            event, self.event = self.event, None
            self.bus.call(*self.ARGS, "EndFeedback", GLib.Variant("(u)", (event,)), None, Gio.DBusCallFlags.NONE, 5000, None, None)

    def _rings(self, bus, result):
        self.asked = False
        try:
            self.event = bus.call_finish(result).unpack()[0]
        except GLib.Error as e:
            return log(f"could not ring: {e.message}")
        if not self.wanted:                                   # it stopped meanwhile
            self.ring(False)


class CallApp:
    def __init__(self, phone, screener, name, bus, rings=True, wake=""):
        """phone: phone.Phone; name(number): the contact's name, or the number."""
        self.phone, self.s, self.name, self.bus, self.wake = phone, screener, name, bus, wake
        self.woken, self.readers = False, set()               # readers: programs that show our calls themselves
        screener.carded = lambda: not self.readers and screener.cfg["notify"].strip() == "yes"
        self.shown, self.silent, self.count, self.ticking = {}, set(), 0, False
        self.ringer = Ringer(bus) if rings else None
        self.node = Gio.DBusNodeInfo.new_for_xml(XML)
        bus.register_object(PATH, self.node.lookup_interface(OM), self._objects, None, None)
        Gio.bus_own_name_on_connection(bus, NAME, Gio.BusNameOwnerFlags.NONE, lambda *_: log("this phone's call app"),
                                       lambda *_: log("another program is the phone's call app; that one rings"))

    # ---- what is shown ----
    def look(self, call):
        """The properties of one call, or None: it is Doorman's for now."""
        path, c = call
        held = self.s.calls.get(path)
        if "state" not in c or held and held["stage"] != "ringing-owner":
            return None
        number = history.pretty(c["number"])
        name = self.name(number)
        return {"Inbound": not c["outgoing"], "State": INCOMING if held else STATES.get(c["state"], 0), "Id": c["number"],
                "DisplayName": name if name != number else "", "ImagePath": "", "Protocol": "tel", "CanDtmf": True,
                "Encrypted": False, "Hints": {"ui-active": GLib.Variant("b", True)}}

    def update(self):
        now = {c[0]: p for c in self.phone.calls.items() if (p := self.look(c))}
        for path in [p for p in self.shown if p not in now]:
            _props, at, registered = self.shown.pop(path)
            self.silent.discard(path)
            self.bus.unregister_object(registered)
            self._signal(PATH, OM, "InterfacesRemoved", GLib.Variant("(oas)", (at, [CALL])))
        for path, props in now.items():
            if path not in self.shown:
                self.count += 1
                at = f"{PATH}/Call/{self.count}"
                registered = self.bus.register_object(at, self.node.lookup_interface(CALL),
                                                      lambda *a, path=path: self._method(path, a[4], a[5], a[6]),
                                                      lambda _b, _s, _p, _i, key, path=path: self._value(path, key), None)
                self.shown[path] = [props, at, registered]
                self._signal(PATH, OM, "InterfacesAdded", GLib.Variant("(oa{sa{sv}})", (at, {CALL: variants(props)})))
            elif (old := self.shown[path][0]) != props and (new := {k: v for k, v in props.items() if k != "Hints" and v != old[k]}):
                self.shown[path][0] = props
                self._signal(self.shown[path][1], PROPS, "PropertiesChanged",
                             GLib.Variant("(sa{sv}as)", (CALL, variants(new), [])))
        states = {path: p[0]["State"] for path, p in self.shown.items()}
        rings_in = INCOMING in states.values()
        if rings_in and not self.woken:
            self.show_screen()
        self.woken = rings_in
        self.card(next((p for p, s in states.items() if s == INCOMING), None))
        if self.ringer:
            self.ringer.ring(ACTIVE not in states.values() and
                             any(s == INCOMING and path not in self.silent for path, s in states.items()))
        if self.phone.calls and not self.ticking:             # the screening moves on without the modem saying so
            self.ticking = True
            GLib.timeout_add(300, self._tick)

    def card(self, path):
        """The ringing call as a notification, unless the shell has a screen for it."""
        if path is None or self.readers:
            return self.s.notices.quiet()
        props = self.shown[path][0]

        def answer(token):
            self._do(path, "Accept")
            self.s.show(token=token)
        self.s.notices.ring(props["DisplayName"] or history.pretty(props["Id"]),
                            {"answer": answer, "decline": lambda _t: self._do(path, "Hangup"), "default": lambda t: self.s.show(token=t)})

    def show_screen(self):
        """A call must be seen: the screensaver ends, a dark screen lights. What a desktop does not know it ignores.
        `wake`, a command, for one that knows none of these."""
        for name, path, method in (("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver", "SimulateUserActivity"),
                                   ("org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement", "wakeup")):
            self.bus.call(name, path, name, method, None, None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None, None)
        for name, path in (("org.mate.ScreenSaver", "/org/mate/ScreenSaver"), ("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver")):
            self.bus.call(name, path, name, "SetActive", GLib.Variant("(b)", (False,)), None, Gio.DBusCallFlags.NO_AUTO_START,
                          3000, None, None)
        if self.wake.strip():
            try:
                subprocess.Popen(command(self.wake), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
            except OSError as e:
                log(f"could not light the screen: {e}")

    def _tick(self):
        self.ticking = False
        self.update()
        return False

    def _signal(self, path, interface, name, args):
        self.bus.emit_signal(None, path, interface, name, args)

    # ---- asked over the bus ----
    def _objects(self, _b, sender, _p, _i, _m, _a, call):
        if sender not in self.readers:
            self.readers.add(sender)
            Gio.bus_watch_name_on_connection(self.bus, sender, Gio.BusNameWatcherFlags.NONE, None, lambda *_: self.readers.discard(sender))
        call.return_value(GLib.Variant("(a{oa{sa{sv}}})", ({at: {CALL: variants(p)} for p, at, _r in self.shown.values()},)))

    def _value(self, path, key):
        return GLib.Variant(TYPES[key], self.shown[path][0][key])

    def _method(self, path, method, args, call):
        call.return_value(None)
        self._do(path, method, args)

    def _do(self, path, method, args=None):
        if method == "Accept" and path in self.s.calls:
            self.s.take()
        elif method == "Accept":
            self.phone.answer(path)
        elif method == "Hangup":
            self.phone.hang_up(path)
        elif method == "SendDtmf":
            self.phone.key(path, args.unpack()[0])
        elif method == "Silence":
            self.silent.add(path)
            self.update()


def variants(props):
    return {k: GLib.Variant(TYPES[k], v) for k, v in props.items()}
