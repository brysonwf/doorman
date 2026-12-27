#!/usr/bin/env python3
"""A ringing call on a desktop that has no call screen of its own: a notification with Answer and Decline, and the screen lights.
With a fake ModemManager and a fake desktop. Run: python3 test/test_card.py"""
import os, subprocess, sys, time, unittest
import dbus, dbusmock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fakes import Fake

NOTE, NOTE_PATH = "org.freedesktop.Notifications", "/org/freedesktop/Notifications"
KDE, KDE_PATH = "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement"


class CardTest(Fake):
    RING, NOTIFY = "", "yes"
    OPEN = "sh -c 'echo \"token=$XDG_ACTIVATION_TOKEN\" >> {tmp}/opened'"

    def setUp(self):
        self.servers = []
        self.desk = self.server(NOTE, NOTE_PATH, [("Notify", "susssasa{sv}i", "u", "self.n = getattr(self, 'n', 40) + 1; ret = dbus.UInt32(self.n)"),
                                                  ("CloseNotification", "u", "", "")])
        self.power = self.server(KDE, KDE_PATH, [("wakeup", "", "", "")])
        super().setUp()
        with open(f"{self.tmp}/doorman.conf", "a") as f:
            f.write("screen = no\n")

    def server(self, name, path, methods):
        self.servers.append(self.spawn_server(name, path, name, system_bus=False, stdout=subprocess.DEVNULL))
        mock = dbus.Interface(self.bus.get_object(name, path), dbusmock.MOCK_IFACE)
        mock.AddMethods(name, methods)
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


if __name__ == "__main__":
    unittest.main()
