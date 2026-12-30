#!/usr/bin/env python3
"""Sending a text from the window, with a pretend modem (needs GTK 4, libadwaita, xvfb-run and xdotool for a real finger).
Run: python3 test/test_send.py"""
import os, shutil, subprocess, sys, tempfile, unittest
from datetime import datetime
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from doormanlib import conversation, history, outbox

HER = "(555) 555-0142"


class OutboxTest(unittest.TestCase):
    def setUp(self):
        self.folder, self.modem = tempfile.mkdtemp(), []
        self.box = self.make()

    def tearDown(self):
        shutil.rmtree(self.folder)

    def make(self):
        return outbox.Outbox(self.folder, lambda: None, lambda n, t, done: self.modem.append((t, done)),
                             lambda n, p, done, handed: self.modem.append((p, done, handed)))

    def states(self):
        return [(e["items"][0][1], e["state"]) for e in self.box.entries()]

    def log(self, text, at=None):
        outbox.texts.write(self.folder, "out", "+15555550142", text, at)

    def test_one_after_the_other_and_into_the_history(self):
        self.box.add(HER, "one")
        self.box.add(HER, "one")
        self.assertEqual([t for t, _d in self.modem], ["one"])                  # the second waits for the first
        self.assertEqual(self.states(), [("one", "sending")] * 2)
        self.modem[0][1](None)
        self.modem[0][1](None)                                                  # an answer that comes twice
        self.assertEqual(self.states(), [("one", "sent"), ("one", "sending")])
        self.log("one")
        self.assertEqual(self.states(), [("one", "sending")])                   # the history has one of them
        self.modem[1][1](None)
        self.assertEqual(len(self.modem), 2)

    def test_not_sent_is_kept_and_tried_again(self):
        self.box.add(HER, "hello")
        self.modem[0][1]("no signal")
        self.assertEqual((self.box.entries()[0]["why"], self.states()), ("no signal", [("hello", "failed")]))
        self.box = self.make()                                                  # the window started again
        self.assertEqual(self.states(), [("hello", "failed")])
        self.box.again(self.box.items[0]["id"])
        self.assertEqual((len(self.modem), self.states()), (2, [("hello", "sending")]))
        self.box = self.make()                                                  # it ended before the modem answered
        self.assertEqual((len(self.modem), self.states()), (2, [("hello", "failed")]))       # never sent twice by itself

    def test_nobody_wrote_it_down(self):
        self.box.add(HER, "hello")
        self.modem[0][1](None)
        self.box.items[0]["done"] -= outbox.LATE + 1
        self.assertEqual((self.states(), [e["items"] for e in history.texts(self.folder)]), ([], [[("you", "hello")]]))

    def test_a_picture_holds_up_no_text(self):
        self.box.add(HER, "file:///tmp/a.png")
        self.box.add(HER, "hello")
        self.assertEqual([m[0] for m in self.modem], ["/tmp/a.png", "hello"])
        self.modem[0][2]()
        self.assertEqual(self.states()[0][1], "sending")                        # on its way is not sent
        self.box = self.make()
        self.assertEqual(self.states(), [("hello", "failed")])                  # the picture goes on without the window


class CellsTest(unittest.TestCase):
    def shapes(self, *entries):
        entries = [{"when": datetime(2026, 12, 17, *t), "kind": "text", "items": [(s, x)], **more} for t, s, x, more in entries]
        return [c[3:5] if c[0] in ("bubble", "picture") else c[1] if c[0] == "label" else c[0] for c in conversation.cells(entries, [])]

    def test_groups_and_stamps(self):
        got = self.shapes(((8, 0), "them", "a", {}), ((8, 1), "them", "file:///x.png", {}), ((8, 2), "them", "c", {}), ((8, 3), "you", "d", {}),
                          ((9, 30), "you", "e", {}))
        self.assertEqual(got[1:5] + got[6:], [(False, True), (True, True), (True, False), (False, False), (False, False), "Sent"])

    def test_sent_only_once_it_is(self):
        one = ((8, 0), "you", "a", {})
        for state, last in (("sending", (True, False)), ("sent", "Sent"), ("failed", "again")):
            self.assertEqual(self.shapes(one, ((8, 1), "you", "b", {"state": state, "id": 1}))[-1], last)


@unittest.skipUnless(shutil.which("xvfb-run") and shutil.which("xdotool"), "needs xvfb-run and xdotool")
class FingerTest(unittest.TestCase):
    def test_one_tap_one_text(self):
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
        env |= {"XDG_RUNTIME_DIR": tempfile.mkdtemp(), "ADW_DISABLE_PORTAL": "1", "GDK_DEBUG": "no-portals"}
        done = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 508x714x24", "dbus-run-session", "--", "python3", os.path.join(HERE, "use_send.py")],
                              env=env, capture_output=True, text=True, timeout=90)
        self.assertIn("all good", done.stdout, done.stdout + done.stderr)
        print(*[row for row in done.stdout.splitlines() if " ms" in row], sep="\n")


if __name__ == "__main__":
    unittest.main()
