#!/usr/bin/env python3
"""Doorman in the tray, asked the way a desktop asks: gray, green with a new message, a click opens the window and it is gray again, and
the window closed leaves the icon. Needs PySide6, Kirigami and dbus-run-session. Run: python3 test/test_tray.py"""
import importlib.util, os, shutil, subprocess, sys, tempfile, time, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from doormanlib import trayicon
from window_kit import screen
W, ITEM, MENU = "org.kde.StatusNotifierWatcher", "org.kde.StatusNotifierItem", "com.canonical.dbusmenu"


class NewTest(unittest.TestCase):
    def test_what_counts_as_new(self):
        d = tempfile.mkdtemp()
        with open(f"{d}/calls.log", "w") as f:
            f.write("2026-12-16 09:00:00\tmodem\t+15555550142\tleft a message (3 s)\tHi\n"
                    "2026-12-17 09:00:00\tmodem\t+15555550142\tyou called (9 s)\n2026-12-17 10:00:00\tmodem\t+15555550142\tyou answered (61 s)\n")
        with open(f"{d}/texts.log", "w") as f:
            f.write("2026-12-16 10:00:00\tin\t+15555550111\tHello\n2026-12-17 11:00:00\tout\t+15555550142\tBye\n")
        self.assertEqual(trayicon.newest(d), "2026-12-16 10:00:00")
        with open(f"{d}/calls.log", "a") as f:
            f.write("2026-12-17 12:00:00\tmodem\t+15555550142\tmissed call\n")
        self.assertEqual(trayicon.newest(d), "2026-12-17 12:00:00")
        shutil.rmtree(d)


def desk(folder):
    """Runs on the test's own screen and bus: a panel on a connection of its own, and doorman-window in this program."""
    from doormanlib import window
    made = []

    class Window(window.Window):
        def __init__(self, *a):
            super().__init__(*a)
            made.append(self)
    window.Window = Window
    from gi.repository import Gio, GLib
    address, flags = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION), Gio.DBusConnectionFlags
    bus = Gio.DBusConnection.new_for_address_sync(address, flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION)
    came, steps = [], []
    node = Gio.DBusNodeInfo.new_for_xml(f'<node><interface name="{W}"><method name="RegisterStatusNotifierItem">'
                                        '<arg type="s" direction="in"/></method></interface></node>')
    bus.register_object("/StatusNotifierWatcher", node.interfaces[0], lambda *a: (came.append(a[5].unpack()[0]), a[6].return_value(None)),
                        None, None)
    Gio.bus_own_name_on_connection(bus, W, 0, None, None)

    def ask(where, interface, name, args, then=lambda _r: None):
        bus.call(came[0], where, interface, name, args, None, 0, 2000, None, lambda b, r: then(b.call_finish(r).unpack()))

    def note(what):
        shown = made[0].view.isVisible()
        ask("/StatusNotifierItem", "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (ITEM, "IconName")),
            lambda r: steps.append((what, len(came), r[0], shown)))

    def message():
        with open(f"{folder}/msgs/calls.log", "a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\tmodem\t+15555550142\tleft a message (3 s)\tHi\n")
    click = GLib.Variant("(ii)", (1, 1)), GLib.Variant("(isvu)", (2, "clicked", GLib.Variant("s", ""), 0))
    for seconds, step in ((2, lambda: note("hidden, nothing new")), (3, message), (5.5, lambda: note("a message")),
                          (6, lambda: ask("/StatusNotifierItem", ITEM, "Activate", click[0])), (9, lambda: note("clicked")),
                          (10, lambda: made[0].view.close()), (11, lambda: note("closed")),
                          (11.5, lambda: ask("/StatusNotifierItem", ITEM, "Activate", click[0])), (13, lambda: note("clicked")),
                          (13.5, lambda: ask("/StatusNotifierItem", ITEM, "Activate", click[0])), (14.5, lambda: note("clicked again")),
                          (15, lambda: ask("/MenuBar", MENU, "Event", click[1]))):
        GLib.timeout_add(int(seconds * 1000), lambda step=step: step() and False)
    GLib.timeout_add(20000, os._exit, 1)
    os._exit = lambda code, end=os._exit: (print([*steps, "quit"], flush=True), end(code))
    window.run(f"{folder}/msgs", f"{folder}/doorman.conf", ["background:1"])


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "needs PySide6")
class IconTest(unittest.TestCase):
    def test_as_a_desktop_asks(self):
        t = tempfile.mkdtemp()
        os.makedirs(f"{t}/msgs")
        with open(f"{t}/msgs/calls.log", "w") as f:
            f.write("2026-12-16 09:00:00\tmodem\t+15555550142\tleft a message (3 s)\tOld news\n")
        with open(f"{t}/doorman.conf", "w") as f:
            f.write(f"[doorman]\nmessages = {t}/msgs\n")
        done = subprocess.run(["dbus-run-session", "--", sys.executable, __file__, "desk", t], env=screen("monitor") | {"HOME": t},
                              capture_output=True, text=True, timeout=60)
        gray, green = trayicon.ICONS
        want = [("hidden, nothing new", 1, gray, False), ("a message", 1, green, False), ("clicked", 1, gray, True), ("closed", 1, gray, False),
                ("clicked", 1, gray, True), ("clicked again", 1, gray, False),
                "quit"]
        self.assertIn(str(want), done.stdout, done.stdout + done.stderr)


if __name__ == "__main__":
    desk(sys.argv[2]) if sys.argv[1:2] == ["desk"] else unittest.main()
