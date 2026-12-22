#!/usr/bin/env python3
"""Doorman as the phone's call app (org.gnome.Calls), its ringing, and your typed words to a caller; with a fake
ModemManager and a fake feedbackd. Run: python3 test/test_callapp.py"""
import os, subprocess, sys, time, unittest
import dbus, dbusmock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fakes import Fake

CALLS, PATH = "org.gnome.Calls", "/org/gnome/Calls"
FEEDBACK = "org.sigxcpu.Feedback"


class CallAppTest(Fake):
    RING = ""                                                 # the phone's own ringtone

    def setUp(self):
        self.feedback = self.spawn_server(FEEDBACK, "/org/sigxcpu/Feedback", FEEDBACK, system_bus=False,
                                          stdout=subprocess.DEVNULL)
        self.ringer = dbus.Interface(self.bus.get_object(FEEDBACK, "/org/sigxcpu/Feedback"), dbusmock.MOCK_IFACE)
        self.ringer.AddMethods(FEEDBACK, [("TriggerFeedback", "ssa{sv}i", "u", "ret = dbus.UInt32(7)"),
                                          ("EndFeedback", "u", "", "")])
        self.saver = self.spawn_server("org.mate.ScreenSaver", "/org/mate/ScreenSaver", "org.mate.ScreenSaver",
                                       system_bus=False, stdout=subprocess.DEVNULL)
        self.saving = dbus.Interface(self.bus.get_object("org.mate.ScreenSaver", "/org/mate/ScreenSaver"), dbusmock.MOCK_IFACE)
        self.saving.AddMethod("", "SetActive", "b", "", "")
        super().setUp()

    def tearDown(self):
        super().tearDown()
        for server in (self.feedback, self.saver):
            server.terminate()
            server.wait()

    def screen(self, on):
        with open(f"{self.tmp}/doorman.conf", "a") as f:
            f.write(f"screen = {'yes' if on else 'no'}\n")

    def shown(self):
        """What a phone shell sees: [(path, properties)]."""
        om = dbus.Interface(self.bus.get_object(CALLS, PATH), "org.freedesktop.DBus.ObjectManager")
        return [(p, i["org.gnome.Calls.Call"]) for p, i in om.GetManagedObjects().items()]

    def on(self, path):
        return dbus.Interface(self.bus.get_object(CALLS, path), "org.gnome.Calls.Call")

    def rang(self):
        return [str(c[1]) for c in self.ringer.GetCalls()]

    def test_a_call_rings_and_the_lock_screen_answers_it(self):
        self.screen(False)
        self.ring(1)
        time.sleep(1)
        [(path, call)] = self.shown()
        self.assertEqual((call["State"], call["Inbound"], call["Id"]), (5, True, "+15555550123"))
        self.assertEqual([(str(c[1]), bool(c[2][0])) for c in self.saving.GetCalls()], [("SetActive", False)])
        self.assertEqual(self.rang(), ["TriggerFeedback"])
        self.on(path).Accept()
        time.sleep(.8)
        self.assertIn("Accept", self.called())
        self.assertEqual(self.shown()[0][1]["State"], 1)
        self.assertEqual(self.rang(), ["TriggerFeedback", "EndFeedback"])
        self.on(path).Hangup()
        time.sleep(.8)
        self.assertEqual(self.shown(), [])
        self.assertIn("you answered", self.call_log()[-1][3])

    def test_silenced_it_can_still_be_answered(self):
        self.screen(False)
        self.ring(2)
        time.sleep(1)
        [(path, _call)] = self.shown()
        self.on(path).Silence()
        time.sleep(.8)
        self.assertEqual(self.rang(), ["TriggerFeedback", "EndFeedback"])
        self.assertEqual(self.shown()[0][1]["State"], 5)

    def test_a_screened_call_shows_only_after_1(self):
        self.ring(3)
        time.sleep(1)
        self.assertEqual((self.shown(), self.rang()), ([], []))
        self.caller("DtmfReceived", "s", ["1"])
        time.sleep(.8)
        [(path, call)] = self.shown()
        self.assertEqual((call["State"], self.rang()), (5, ["TriggerFeedback"]))
        self.on(path).Accept()
        time.sleep(1.2)
        self.assertEqual(self.shown()[0][1]["State"], 1)
        self.assertEqual(self.call_log()[-1][3], "you took the call (pressed 1)")

    def test_a_blocked_number_is_turned_away(self):
        with open(f"{self.tmp}/contacts.json", "w") as f:
            f.write('{"(555) 555-0123": {"auto": true, "blocked": true}}')
        self.ring(4)
        time.sleep(1)
        self.assertEqual((self.called(), self.rang(), self.call_log()[-1][3]), (["Hangup"], [], "blocked"))

    def test_your_words_are_said_to_the_caller_and_kept(self):
        self.ring(5)
        time.sleep(1.2)                                       # the greeting plays
        say = dbus.Interface(self.bus.get_object("app.doorman", "/app/doorman"), "app.doorman.Caller").Say
        say("(555) 555-0123", "I am driving; back in 5")
        time.sleep(1.5)
        with open(f"{self.tmp}/spoken") as f:
            self.assertEqual(f.read(), "I am driving; back in 5\n")
        with self.assertRaises(dbus.DBusException):
            say("(555) 555-0199", "nobody there")
        self.caller("StateChanged", "iiu", [4, 7, 0])
        time.sleep(1)
        self.assertEqual(self.call_log()[-1][4], "⟦I am driving; back in 5⟧")


if __name__ == "__main__":
    unittest.main()
