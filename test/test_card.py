#!/usr/bin/env python3
"""A ringing call on a desktop that has no call screen of its own: a notification with Answer and Decline, and the screen lights.
With a fake ModemManager and a fake desktop. Run: python3 test/test_card.py"""
import os, subprocess, sys, tempfile, time, unittest
import dbus, dbusmock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fakes import Fake

NOTE, NOTE_PATH = "org.freedesktop.Notifications", "/org/freedesktop/Notifications"
KDE, KDE_PATH = "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement"
SAVER, SAVER_PATH = "org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver"
KEYS, POWERDEVIL = "org.kde.kglobalaccel", "/component/org_kde_powerdevil"
SENSOR, SENSOR_PATH = "net.hadess.SensorProxy", "/net/hadess/SensorProxy"
COMPONENT = "org.kde.kglobalaccel.Component"


class CardTest(Fake):
    RING, NOTIFY = "", "yes"
    OPEN = "sh -c 'echo \"token=$XDG_ACTIVATION_TOKEN\" >> {tmp}/opened'"

    def setUp(self):
        self.servers, self.cards_dir = [], tempfile.mkdtemp()
        fake = os.path.join(self.cards_dir, "card")              # stands in for doorman-callcard: writes down what it is told
        with open(fake, "w") as f:
            f.write(f'#!/bin/sh\necho "$*" >> {self.cards_dir}/said\n[ -e {self.cards_dir}/refused ] && exit 3\n'
                    f'(while [ ! -e {self.cards_dir}/press ]; do sleep .1; done; cat {self.cards_dir}/press) &\n'
                    f'while read -r w; do echo "$w" >> {self.cards_dir}/said; done\necho over >> {self.cards_dir}/said\nkill $!\n')
        os.chmod(fake, 0o755)
        os.environ["DOORMAN_CALLCARD"] = fake
        self.saver = self.server(SAVER, SAVER_PATH, [("GetActive", "", "b", f"ret = {'locked' in self._testMethodName}"),
                                                     ("SimulateUserActivity", "", "", "")])
        self.keys = self.server(KEYS, POWERDEVIL, [("invokeShortcut", "s", "", "")], COMPONENT)
        self.sensor = self.server(SENSOR, SENSOR_PATH, [("ClaimProximity", "", "", ""), ("ReleaseProximity", "", "", "")])
        self.desk = self.server(NOTE, NOTE_PATH, [("Notify", "susssasa{sv}i", "u", "self.n = getattr(self, 'n', 40) + 1; ret = dbus.UInt32(self.n)"),
                                                  ("CloseNotification", "u", "", "")])
        self.ringer = self.server("org.sigxcpu.Feedback", "/org/sigxcpu/Feedback",
                                  [("TriggerFeedback", "ssa{sv}i", "u", "ret = dbus.UInt32(7)"), ("EndFeedback", "u", "", "")])
        self.power = self.server(KDE, KDE_PATH, [("wakeup", "", "", "")])
        super().setUp()
        with open(f"{self.tmp}/doorman.conf", "a") as f:
            f.write("screen = no\n")

    def server(self, name, path, methods, interface=None):
        self.servers.append(self.spawn_server(name, path, interface or name, system_bus=False, stdout=subprocess.DEVNULL))
        mock = dbus.Interface(self.bus.get_object(name, path), dbusmock.MOCK_IFACE)
        mock.AddMethods(interface or name, methods)
        return mock

    def tearDown(self):
        super().tearDown()
        for server in self.servers:
            server.terminate()
            server.wait()

    def cards(self):
        return [c[2] for c in self.desk.GetCalls() if c[1] == "Notify" and c[2][6].get("category") == "call.incoming"]

    def closed(self):
        return [int(c[2][0]) for c in self.desk.GetCalls() if c[1] == "CloseNotification"]

    def tap(self, action, token=None):
        if token:
            self.desk.EmitSignal(NOTE, "ActivationToken", "us", [41, token])
        self.desk.EmitSignal(NOTE, "ActionInvoked", "us", [41, action])
        time.sleep(1)

    def opened(self):
        with open(f"{self.tmp}/opened") as f:
            return f.read().split()

    def test_answered_from_the_notification(self):
        self.ring(1)
        time.sleep(1)
        [card] = self.cards()
        self.assertEqual((str(card[4]), int(card[6]["urgency"]), int(card[7])), ("(555) 555-0123", 2, 0))
        self.assertEqual([str(a) for a in card[5]], ["default", "Open", "answer", "Answer", "decline", "Decline"])
        self.assertEqual([str(c[1]) for c in self.power.GetCalls()], ["wakeup"])
        self.tap("answer", "pass-1")
        self.assertIn("Accept", self.called())
        self.assertEqual(self.closed(), [41])
        self.assertEqual(self.opened()[-1], "token=pass-1")

    def test_declined_from_the_notification(self):
        self.ring(2)
        time.sleep(1)
        self.tap("decline")
        self.assertEqual((self.called(), self.closed()), (["Hangup"], [41]))

    def test_the_caller_gives_up(self):
        self.ring(3)
        time.sleep(1)
        self.caller("StateChanged", "iiu", [3, 7, 0])
        time.sleep(1)
        self.assertEqual(self.closed(), [41])

    def test_a_shell_with_a_call_screen_gets_no_second_one(self):
        shell = dbus.Interface(self.bus.get_object("org.gnome.Calls", "/org/gnome/Calls"), "org.freedesktop.DBus.ObjectManager")
        shell.GetManagedObjects()
        self.ring(4)
        time.sleep(1)
        self.assertEqual(self.cards(), [])

    def said(self):
        try:
            with open(f"{self.cards_dir}/said") as f:
                return f.read().splitlines()
        except FileNotFoundError:
            return []

    def press(self, word):
        with open(f"{self.cards_dir}/press.new", "w") as f:
            f.write(word + "\n")
        os.rename(f"{self.cards_dir}/press.new", f"{self.cards_dir}/press")
        time.sleep(1)

    def rang(self):
        return [str(c[1]) for c in self.ringer.GetCalls()]

    def test_locked_the_card_answers_and_hangs_up(self):
        self.ring(5)
        time.sleep(1.2)
        self.assertEqual((self.said(), self.cards()), (["(555) 555-0123 "], []))
        self.press("answer")
        self.assertIn("Accept", self.called())
        self.assertEqual(self.said()[1:], ["active"])
        self.call.EmitSignal("org.freedesktop.ModemManager1.Call", "StateChanged", "iiu", [4, 7, 0])
        time.sleep(1)
        self.assertEqual(self.said()[-1], "over")

    def test_locked_the_card_declines(self):
        self.ring(6)
        time.sleep(1.2)
        self.press("decline")
        self.assertEqual((self.called(), self.said()[-1]), (["Hangup"], "over"))

    def test_locked_and_not_allowed_there_is_the_notification(self):
        open(f"{self.cards_dir}/refused", "w").close()
        self.ring(7)
        time.sleep(1.5)
        self.assertEqual((len(self.said()), len(self.cards())), (1, 1))

    def test_locked_and_its_screen_goes_the_card_comes_back(self):
        self.ring(9)
        time.sleep(1.2)
        self.assertEqual(len(self.said()), 1)
        subprocess.run(["pkill", "-f", f"{self.cards_dir}/card"], check=True)
        time.sleep(1.5)
        self.assertEqual((self.said(), self.cards()), (["(555) 555-0123 "] * 2, []))
        self.press("answer")
        self.assertIn("Accept", self.called())

    def test_locking_and_unlocking_during_a_call(self):
        self.ring(8)
        time.sleep(1)
        self.assertEqual((self.said(), len(self.cards())), ([], 1))
        self.tap("answer")
        self.saver.EmitSignal(SAVER, "ActiveChanged", "b", [True])
        time.sleep(1)
        self.assertEqual(self.said(), ["(555) 555-0123  --active"])
        self.saver.EmitSignal(SAVER, "ActiveChanged", "b", [False])
        time.sleep(1)
        self.assertEqual(self.said()[-1], "over")

    def test_volume_and_power_key_silence_the_ring(self):
        for n, (component, key) in enumerate((("kmix", "decrease_volume"), ("org_kde_powerdevil", "Turn Off Screen"))):
            with self.subTest(key):
                self.ring(10 + n)
                time.sleep(1)
                self.keys.EmitSignal(COMPONENT, "globalShortcutPressed", "ssx", [component, "Launch", 0])
                time.sleep(.6)
                self.assertNotIn("EndFeedback", self.rang()[-1:])
                self.keys.EmitSignal(COMPONENT, "globalShortcutPressed", "ssx", [component, key, 0])
                time.sleep(.6)
                self.assertEqual(self.rang()[-1], "EndFeedback")
                self.assertEqual(self.called(), [])              # it still can be answered
                self.caller("StateChanged", "iiu", [3, 7, 0])
                time.sleep(.6)

    def near(self, near):
        self.sensor.EmitSignal("org.freedesktop.DBus.Properties", "PropertiesChanged", "sa{sv}as",
                               [SENSOR, {"ProximityNear": dbus.Boolean(near)}, dbus.Array([], signature="s")])
        time.sleep(.6)

    def test_dark_at_the_ear(self):
        self.ring(20)
        time.sleep(1)
        self.near(True)                                       # it rings in a pocket: that is not the ear
        self.assertEqual(self.keys.GetCalls(), [])
        self.tap("answer")
        self.assertEqual([str(c[1]) for c in self.sensor.GetCalls()], ["ClaimProximity"])
        self.near(True)
        self.assertEqual([str(c[2][0]) for c in self.keys.GetCalls()], ["Turn Off Screen"])
        lit = len(self.power.GetCalls())
        self.near(False)
        self.assertEqual(len(self.power.GetCalls()), lit + 1)
        self.near(True)
        self.caller("StateChanged", "iiu", [4, 7, 0])         # the other side hangs up while it is at the ear
        time.sleep(1)
        self.assertEqual((str(self.sensor.GetCalls()[-1][1]), len(self.power.GetCalls())), ("ReleaseProximity", lit + 2))


if __name__ == "__main__":
    unittest.main()
