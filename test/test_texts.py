#!/usr/bin/env python3
"""A call becomes a text (mode = text): picked up at once, the phone rings meanwhile, no key and no beep. With a fake ModemManager,
feedbackd and callaudiod. Run: python3 test/test_texts.py"""
import os, subprocess, sys, time, unittest
import dbus, dbusmock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_callapp import CallAppTest

AUDIO = "org.mobian_project.CallAudio"


class TextTest(CallAppTest):
    MODE = "text"
    RECORD = f"{sys.executable} {os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_phrases.py')} speech"

    def setUp(self):
        self.audio = self.spawn_server(AUDIO, "/org/mobian_project/CallAudio", AUDIO, system_bus=False, stdout=subprocess.DEVNULL)
        self.mic = dbus.Interface(self.bus.get_object(AUDIO, "/org/mobian_project/CallAudio"), dbusmock.MOCK_IFACE)
        self.mic.AddMethods(AUDIO, [("SelectMode", "u", "b", "ret = True"), ("MuteMic", "b", "b", "ret = True"),
                                    ("EnableSpeaker", "b", "b", "ret = True")])
        super().setUp()

    def tearDown(self):
        self.caller("StateChanged", "iiu", [4, 7, 0])         # the caller hangs up: nothing records on
        time.sleep(.6)
        super().tearDown()
        self.audio.terminate()
        self.audio.wait()

    def muted(self):
        return [bool(c[2][0]) for c in self.mic.GetCalls() if c[1] == "MuteMic"]

    def test_it_rings_while_the_caller_talks_and_stops_when_they_hang_up(self):
        self.ring(1)
        time.sleep(1.6)                                       # 0.5 before the pick up
        self.assertEqual(self.called(), ["Accept"])
        [(_path, call)] = self.shown()
        self.assertEqual((call["State"], self.rang(), self.muted()), (5, ["TriggerFeedback"], [True]))
        self.assertTrue([f for f in os.listdir(f"{self.tmp}/msgs") if f.endswith(".wav")], "not recorded from the first moment")
        self.caller("StateChanged", "iiu", [4, 7, 0])
        time.sleep(1)
        self.assertEqual((self.shown(), self.rang()), ([], ["TriggerFeedback", "EndFeedback"]))
        self.assertEqual(len(self.messages()), 1)
        self.assertIn("left a message", self.call_log()[-1][3])

    def speaker(self):
        return [bool(c[2][0]) for c in self.mic.GetCalls() if c[1] == "EnableSpeaker"]

    def test_the_ring_is_on_the_speakers_and_the_call_you_answer_at_the_ear(self):
        self.ring(4)
        time.sleep(1.6)
        self.assertEqual(self.speaker(), [True])
        self.on(self.shown()[0][0]).Accept()
        time.sleep(1.2)
        self.assertEqual((self.speaker(), self.muted()), ([True, False], [True, False]))

    def test_the_ring_stops_when_the_caller_talks_and_you_hear_them(self):
        self.ring(6)
        time.sleep(4)
        self.assertEqual(self.rang(), ["TriggerFeedback"], "not through the hello")
        time.sleep(4)
        self.assertEqual((self.rang(), self.speaker(), len(self.shown())), (["TriggerFeedback", "EndFeedback"], [True], 1))

    def test_silenced_the_caller_is_not_on_the_speakers(self):
        self.ring(5)
        time.sleep(1.2)
        self.on(self.shown()[0][0]).Silence()
        time.sleep(.6)
        self.assertEqual((self.speaker(), self.rang()), ([True, False], ["TriggerFeedback", "EndFeedback"]))

    def test_a_key_changes_nothing(self):
        self.ring(2)
        time.sleep(1.2)
        self.caller("DtmfReceived", "s", ["1"])
        time.sleep(.6)
        self.assertEqual((self.called(), self.rang()), (["Accept"], ["TriggerFeedback"]))

    def test_dismissed_it_is_quiet_and_the_message_goes_on(self):
        self.ring(3)
        time.sleep(1.2)
        self.on(self.shown()[0][0]).Hangup()
        time.sleep(.6)
        self.assertEqual((self.shown(), self.rang(), self.called()), ([], ["TriggerFeedback", "EndFeedback"], ["Accept"]))
        time.sleep(1.5)                                       # the longest message, 2 s
        self.assertEqual((self.called(), len(self.messages())), (["Accept", "Hangup"], 1))

    def test_answered_it_is_yours_and_the_microphone_is_on(self):
        self.ring(4)
        time.sleep(1.2)
        self.on(self.shown()[0][0]).Accept()
        time.sleep(1.2)
        self.assertEqual((self.called(), self.shown()[0][1]["State"], self.muted()), (["Accept"], 1, [True, False]))
        self.assertEqual(self.rang(), ["TriggerFeedback", "EndFeedback"])
        self.assertIn("you picked up", self.call_log()[-1][3])

    def test_words_are_transcribed_live(self):
        self.ring(5)
        time.sleep(2.2)
        with open(f"{self.tmp}/live.log") as f:
            self.assertIn("hello from the test", f.read())


for inherited in [n for n in dir(CallAppTest) if n.startswith("test_") and n not in vars(TextTest)]:
    setattr(TextTest, inherited, None)                        # those are for the menu
del CallAppTest

if __name__ == "__main__":
    unittest.main()
