#!/usr/bin/env python3
"""doorman-window: reading calls.log into chat items, and (with GTK 4 + libadwaita + xvfb-run) drawing the window.
Run: python3 test/test_window.py"""
import os, shutil, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from doormanlib import history


class HistoryTest(unittest.TestCase):
    def test_items(self):
        self.assertEqual(history.items("left a message (14 s)", "Call me back"), [("them", "Call me back")])
        self.assertEqual(history.items("left a message (9 s)", "msg-1.wav"), [("them", "Voice message, 9 s (no text)")])
        self.assertEqual(history.items("you picked up during the message (pressed 1)", ""),
                         [("them", "Pressed 1"), ("you", "You picked up")])
        self.assertEqual(history.items("not answered (picked up on the phone, or the caller was gone)", ""),
                         [("note", "Not answered")])

    def test_past_reads_the_log_newest_last(self):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "calls.log"), "w") as f:
            f.write("2026-12-16 09:00:00\tmodem\t+15555550142\tleft a message (3 s)\tHi there\n"
                    "garbage line\n2026-12-17 10:00:00\tsip\tunknown\tyou took the call\n")
        calls = history.past(d)
        self.assertEqual([c["number"] for c in calls], ["(555) 555-0142", "unknown"])
        self.assertEqual(calls[1]["items"], [("you", "You picked up")])
        shutil.rmtree(d)

    def test_texts_mix_in_by_time(self):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "calls.log"), "w") as f:
            f.write("2026-12-17 09:00:00\tmodem\t+15555550142\tleft a message (3 s)\tHi there\n")
        with open(os.path.join(d, "texts.log"), "w") as f:
            f.write("2026-12-17 08:00:00\tin\t+15555550111\tRunning late\tsee you\n"
                    "bad\n2026-12-17 10:00:00\tout\t+15555550142\tGot it, thanks\n")
        past = history.past(d)
        self.assertEqual([e["kind"] for e in past], ["text", "call", "text"])
        self.assertEqual(past[0]["items"], [("them", "Running late\tsee you")])
        self.assertEqual(past[2]["items"], [("you", "Got it, thanks")])
        shutil.rmtree(d)

    def test_day_labels(self):
        today = datetime(2026, 12, 17).date()
        self.assertEqual(history.day_label(datetime(2026, 12, 17, 8), today), "Today")
        self.assertEqual(history.day_label(datetime(2026, 12, 16, 8), today), "Yesterday")
        self.assertEqual(history.day_label(datetime(2026, 12, 14, 8), today), "Mon Dec 14")
        self.assertEqual(history.day_label(datetime(2025, 3, 1, 8), today), "Mar 1, 2025")

    def test_now_without_doorman_is_empty(self):
        self.assertEqual(history.now("/nonexistent/doorman-call.json"), [])


@unittest.skipUnless(shutil.which("xvfb-run"), "needs xvfb-run, GTK 4 and libadwaita")
class WindowTest(unittest.TestCase):
    def test_window_draws_live_and_idle(self):
        for mode in ("live", "idle"):
            png = os.path.join(tempfile.mkdtemp(), f"{mode}.png")
            env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
            subprocess.run(["sh", os.path.join(HERE, "..", "tools", "window-demo.sh"), png, mode], env=env,
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
            self.assertGreater(os.path.getsize(png), 10000)


if __name__ == "__main__":
    unittest.main()
