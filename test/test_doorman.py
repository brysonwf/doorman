#!/usr/bin/env python3
"""The call flow, against a fake ModemManager. Run: python3 test/test_doorman.py   (python3-gi, python3-dbusmock, dbus)"""
import json, os, subprocess, sys, time, unittest
import dbus
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fakes import CALL, DOORMAN, MM, MODEM, VOICE, Fake  # noqa: F401


class DoormanTest(Fake):
    def test_no_key_leaves_a_message(self):
        self.ring(1)
        time.sleep(8)      # pick up 0.5 + greeting 1 + wait 1 + beep 1 + message 2 + slack
        self.assertEqual(self.called(), ["Accept", "Hangup"])
        [m] = self.messages()
        self.assertEqual(m["number"], "+15555550123")
        self.assertTrue(os.path.exists(f"{self.tmp}/msgs/{m['file']}"))   # no transcriber: the audio stays
        [entry] = self.call_log()
        self.assertEqual(entry[2:4], ["+15555550123", "left a message (2 s)"])

    def test_screening_off_only_writes_down(self):
        subprocess.run([sys.executable, DOORMAN, "--config", os.path.join(self.tmp, "doorman.conf"), "--screen", "off"], check=True,
                       stdout=subprocess.DEVNULL)
        self.ring(77)
        time.sleep(1.5)
        self.assertEqual([m for m in self.called() if m == "Accept"], [])
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "opened")))
        self.caller("StateChanged", "iiu", [dbus.Int32(3), dbus.Int32(7), dbus.UInt32(0)])
        time.sleep(.5)
        with open(os.path.join(self.tmp, "msgs", "calls.log")) as f:
            self.assertIn("missed call", f.read())

    def test_message_is_transcribed(self):
        self.ring(9)
        time.sleep(8)
        [m] = self.messages()
        self.assertEqual(m["text"], "hello from the test")
        self.assertIsNone(m["file"])                                      # keep_audio = no: text only
        self.assertEqual([f for f in os.listdir(f"{self.tmp}/msgs") if f.endswith(".wav")], [])
        [entry] = self.call_log()
        self.assertEqual(entry[4], "hello from the test")

    def test_press_1_and_owner_takes_it(self):
        self.ring(2)
        time.sleep(1)                              # greeting playing
        self.caller("DtmfReceived", "s", ["1"])
        time.sleep(1)                              # phone ringing for the owner
        subprocess.run([sys.executable, DOORMAN, "--take"], env=self.env, check=True)
        time.sleep(4)
        self.assertEqual(self.called(), ["Accept"])   # no hang up: the owner has the call
        self.assertEqual(self.messages(), [])

    def test_press_1_not_taken_leaves_a_message(self):
        self.ring(3)
        time.sleep(1)
        self.caller("DtmfReceived", "s", ["1"])
        time.sleep(9)      # ring 2 + sorry 1 + beep 1 + message 2 + slack
        self.assertEqual(self.called(), ["Accept", "Hangup"])
        self.assertEqual(len(self.messages()), 1)

    def test_other_keys_are_ignored(self):
        self.ring(4)
        time.sleep(1)
        self.caller("DtmfReceived", "s", ["5"])
        time.sleep(7)
        self.assertEqual(self.called(), ["Accept", "Hangup"])
        self.assertEqual(len(self.messages()), 1)

    def take(self):
        subprocess.run([sys.executable, DOORMAN, "--take"], env=self.env, check=True)

    def test_owner_picks_up_during_message(self):
        self.ring(10)
        time.sleep(4.5)    # pick up 0.5 + greeting 1 + wait 1 + beep 1: recording now
        self.take()
        time.sleep(2)
        self.assertEqual(self.called(), ["Accept"])   # no hang up: the owner has the call
        [entry] = self.call_log()
        self.assertEqual(entry[3], "you picked up during the message")

    def test_owner_picks_up_during_greeting(self):
        self.ring(11)
        time.sleep(1)
        self.take()
        time.sleep(2)
        self.assertEqual(self.called(), ["Accept"])
        self.assertEqual([e[3] for e in self.call_log()], ["you picked up before the message"])

    def test_live_transcript_while_recording(self):
        self.ring(12)
        time.sleep(6)      # recording from ~3.5 s; live text every 0.5 s
        with open(f"{self.tmp}/live.log") as fh:
            self.assertIn("hello from the test", fh.read())
        with open(f"{self.tmp}/doorman-call.json") as fh:          # what doorman-window shows
            now = json.load(fh)["calls"]
        self.assertEqual([(c["stage"], c["heard"]) for c in now], [("recording", "hello from the test")])
        time.sleep(4)
        self.assertFalse(os.path.exists(f"{self.tmp}/doorman-live.txt"))   # cleared when the call ends
        with open(f"{self.tmp}/doorman-call.json") as fh:
            self.assertEqual(json.load(fh)["calls"], [])

    def test_caller_hangs_up_during_greeting(self):
        self.ring(5)
        time.sleep(1)
        self.caller("StateChanged", "iiu", [4, 7, 0])
        time.sleep(3)
        self.assertEqual(self.called(), ["Accept"])   # no hang up: the caller already left
        self.assertEqual(self.messages(), [])
        self.assertEqual([e[3] for e in self.call_log()], ["hung up during the greeting"])

    def test_answered_on_the_phone_first_is_left_alone(self):
        self.ring(6)
        dbus.Interface(self.bus.get_object(MM, self.path), "org.freedesktop.DBus.Properties").Set(CALL, "State", dbus.Int32(4))
        time.sleep(2)
        self.assertEqual(self.called(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
