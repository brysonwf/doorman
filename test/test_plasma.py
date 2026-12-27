#!/usr/bin/env python3
"""A call while KDE Plasma's KWin is really locked: the installed call card is drawn over the lock, its buttons work, the volume key
silences. KWin runs in a window of Xvfb, xdotool is the finger. Run as a user, with doorman-callcard installed: python3 test/test_plasma.py
Needs kwin-wayland xvfb xdotool imagemagick python3-dbusmock (Debian 13). Pictures go to $PICTURES."""
import os, shutil, subprocess, sys, tempfile, time, unittest
import dbus
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fakes import Fake

CARD, X = "/usr/lib/doorman/doorman-callcard", ":77"
WIDE, TALL = 1200, 900                                                      # a monitor: the card takes its corner
GREEN, RED, GRAY = (0x30, 0xb1, 0x58), (0xff, 0x45, 0x3a), (0x3b, 0x3b, 0x3d)      # Answer; Decline and Hang up; Silence
# as Plasma's own services name them, with Qt's key codes: (who, what, the key, the key's name in X)
SHORTCUTS = (
    ("kmix", "decrease_volume", 0x01000070, "XF86AudioLowerVolume"),
    ("org_kde_powerdevil", "Turn Off Screen", 0x010000b7, "XF86PowerOff"),
)


@unittest.skipUnless(shutil.which("kwin_wayland") and os.access(CARD, os.X_OK), "needs KWin and the installed doorman-callcard")
class Desktop(Fake):
    RING, NOTIFY, OUTPUTS = "", "yes", 1

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.run_dir = tempfile.mkdtemp()
        cls.pictures = os.environ.get("PICTURES") or cls.run_dir
        env = dict(os.environ, DISPLAY=X, XDG_RUNTIME_DIR=cls.run_dir, XDG_CURRENT_DESKTOP="KDE",
                   XDG_MENU_PREFIX="plasma-")                             # without it KWin finds no .desktop files, so no permissions
        env.pop("WAYLAND_DISPLAY", None)
        with open(f"{cls.pictures}/kwin.log", "w") as log:
            cls.programs = [subprocess.Popen(["Xvfb", X, "-screen", "0", f"{WIDE}x{TALL}x24"], stderr=subprocess.DEVNULL)]
            time.sleep(2)
            cls.programs.append(subprocess.Popen(["kwin_wayland", "--x11-display", X, "--width", str(WIDE), "--height", str(TALL),
                                                  "--socket", "card-test", "--output-count", str(cls.OUTPUTS)], env=env, stdout=log, stderr=log))
        os.environ.update(DISPLAY=X, WAYLAND_DISPLAY=f"{cls.run_dir}/card-test")
        time.sleep(4)
        keys = dbus.Interface(cls.bus.get_object("org.kde.kglobalaccel", "/kglobalaccel"), "org.kde.KGlobalAccel")
        for who, what, key, _x in SHORTCUTS:                                # before it locks: the lock screen asks once which keys there are
            keys.doRegister([who, what, who, what])
            keys.setShortcut([who, what, who, what], dbus.Array([key], signature="i"), dbus.UInt32(6))
        cls.saver = dbus.Interface(cls.bus.get_object("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver"),
                                   "org.freedesktop.ScreenSaver")
        cls.programs.append(subprocess.Popen(["gdbus", "call", "--session", "-d", "org.freedesktop.ScreenSaver", "-o", "/org/freedesktop/ScreenSaver",
                                              "-m", "org.freedesktop.ScreenSaver.Lock"], stdout=subprocess.DEVNULL))      # answers when unlocked
        time.sleep(6)

    @classmethod
    def tearDownClass(cls):
        for program in reversed(cls.programs):
            program.terminate()
            program.wait()
        super().tearDownClass()

    def setUp(self):
        self.assertTrue(self.saver.GetActive(), "KWin is not locked")
        super().setUp()
        with open(f"{self.tmp}/doorman.conf", "a", encoding="utf-8") as f:
            f.write("screen = no\n")

    def look(self, name=None):
        """The screen, as {color: the middle of where it is}."""
        raw = subprocess.run(["import", "-window", "root", "-depth", "8", "rgb:-"], capture_output=True, check=True).stdout
        if name:
            subprocess.run(["import", "-window", "root", f"{self.pictures}/{name}.png"], check=True)
        found = {}
        for color in (GREEN, RED, GRAY):
            spots, at = [], raw.find(bytes(color))
            while at >= 0:
                if at % 3 == 0:
                    spots.append((at // 3 % WIDE, at // 3 // WIDE))
                at = raw.find(bytes(color), at + 1)
            if len(spots) > 2000:                                           # a button, not a stray dot
                found[color] = tuple(sum(s[i] for s in spots) // len(spots) for i in (0, 1))
        return found

    def press(self, where):
        x, y = where
        subprocess.run(["xdotool", "mousemove", str(x), str(y - 12), "sleep", ".2", "click", "1"], check=True)
        time.sleep(1.5)


class LockedTest(Desktop):
    def call_in(self, n, name):
        self.assertEqual(self.look(f"{name}-before"), {})
        self.ring(n)
        time.sleep(4)
        seen = self.look(name)
        self.assertEqual(set(seen), {GREEN, RED, GRAY}, "no card over the lock")
        self.assertGreater(min(x for x, _y in seen.values()), WIDE - 24 - 538, "the card is not in the corner")
        return seen

    def test_answer_and_hang_up_over_the_lock(self):
        seen = self.call_in(1, "ringing")
        self.press(seen[GREEN])
        self.assertIn("Accept", self.called())
        talking = self.look("talking")
        self.assertEqual(set(talking), {RED})
        self.press(talking[RED])
        self.assertIn("Hangup", self.called())
        time.sleep(1)
        self.assertEqual(self.look("after"), {})                            # and it is still locked: setUp of the next test asks

    def test_decline_over_the_lock(self):
        self.press(self.call_in(2, "declining")[RED])
        self.assertEqual(self.called(), ["Hangup"])
        self.assertEqual(self.look(), {})

    def test_volume_and_power_key_silence_while_locked(self):
        rang = self.spawn_server("org.sigxcpu.Feedback", "/org/sigxcpu/Feedback", "org.sigxcpu.Feedback", system_bus=False,
                                 stdout=subprocess.DEVNULL)
        mock = dbus.Interface(self.bus.get_object("org.sigxcpu.Feedback", "/org/sigxcpu/Feedback"), "org.freedesktop.DBus.Mock")
        mock.AddMethods("org.sigxcpu.Feedback", [("TriggerFeedback", "ssa{sv}i", "u", "ret = dbus.UInt32(7)"), ("EndFeedback", "u", "", "")])
        try:
            for n, (_who, what, _key, name) in enumerate(SHORTCUTS):
                with self.subTest(what):
                    before = len(mock.GetCalls())
                    self.call_in(3 + n, f"silencing-{name}")
                    subprocess.run(["xdotool", "mousemove", "200", "300", "key", name], check=True)
                    time.sleep(1.5)
                    self.assertEqual([str(c[1]) for c in mock.GetCalls()][before:], ["TriggerFeedback", "EndFeedback"])
                    self.assertEqual(self.called(), [])                     # it still can be answered
                    self.caller("StateChanged", "iiu", [3, 7, 0])
                    time.sleep(1.5)
        finally:
            rang.terminate()
            rang.wait()

    def test_a_program_without_the_desktop_file_gets_nothing(self):
        copy = f"{self.tmp}/doorman-callcard"
        shutil.copy(CARD, copy)
        self.assertEqual(subprocess.run([copy, "Nobody"], env=dict(self.env), stdin=subprocess.DEVNULL, timeout=20, check=False).returncode, 3)


class TwoScreensTest(Desktop):
    OUTPUTS = 2

    def outputs(self, *what):
        env = dict(os.environ, XDG_RUNTIME_DIR=self.run_dir, WAYLAND_DISPLAY="card-test", QT_QPA_PLATFORM="wayland", XDG_CURRENT_DESKTOP="KDE",
                   XDG_SESSION_TYPE="wayland", KSCREEN_BACKEND="kwayland")
        done = subprocess.run(["kscreen-doctor", *what], env=env, capture_output=True, text=True, timeout=20, check=False)
        time.sleep(3)
        return done.stdout + done.stderr

    def cards(self):
        return subprocess.run(["pgrep", "-f", CARD], capture_output=True, text=True, check=False).stdout.split()

    def test_its_screen_goes_and_comes_back_while_it_rings(self):
        """The phone is opened or closed, or the monitor unplugged. The outputs are windows side by side in X."""
        self.assertEqual(self.look(), {})
        self.ring(9)
        time.sleep(4)
        [first] = self.cards()
        names = [w for w in self.outputs("-o").split() if w.startswith("X11-")]
        print("outputs:", names)
        try:
            for name in names:                                              # one after the other; the card is on one of them
                print(self.outputs(f"output.{name}.disable"))
                self.assertEqual(len(self.cards()), 1, f"no card without {name}")
                self.look(f"without-{name}")
                self.outputs(f"output.{name}.enable")
                self.assertEqual(len(self.cards()), 1, f"no card with {name} again")
            self.assertNotEqual(self.cards(), [first], "it never lost its screen: this tests nothing")
            self.assertEqual(self.called(), [])                             # it still rings
        finally:
            self.caller("StateChanged", "iiu", [3, 7, 0])
            time.sleep(1.5)
        self.assertEqual(self.cards(), [])


if __name__ == "__main__":
    unittest.main()
