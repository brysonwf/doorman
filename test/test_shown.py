#!/usr/bin/env python3
"""What the window shows, without a window: the conversation (doormanlib/conversation.py) and the list (doormanlib/listing.py)."""
import os, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from doormanlib import clock, contacts, conversation, history, listing
os.environ.update(XDG_CONFIG_HOME=tempfile.mkdtemp(), XDG_CONFIG_DIRS="/nowhere")

ANN, BOB, NEW = "(555) 555-0142", "(555) 555-0143", "(555) 555-0199"
NOON = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)


def entry(side, text, minutes=0, kind="text", number=ANN, **more):
    return {"when": NOON + timedelta(minutes=minutes), "number": number, "kind": kind, "items": [(side, text)], **more}


class Conversation(unittest.TestCase):
    def kinds(self, entries, current=()):
        return [c[0] if c[0] != "label" else c[1] for c in conversation.cells(entries, list(current))]

    def test_nothing_yet(self):
        self.assertEqual(self.kinds([]), ["No messages yet"])

    def test_a_run_of_bubbles_is_joined(self):
        cells = conversation.cells([entry("them", "one"), entry("them", "two", 1), entry("you", "three", 2)], [])
        self.assertEqual([c[2:5] for c in cells if c[0] == "bubble"], [("them", False, True), ("them", True, False), ("you", False, False)])

    def test_a_pause_brings_a_new_time_and_parts_the_run(self):
        cells = conversation.cells([entry("them", "one"), entry("them", "two", 90)], [])
        self.assertEqual([c[1] for c in cells if c[0] == "label"], ["Today 12:00", "Today 13:30"])
        self.assertEqual([c[3:5] for c in cells if c[0] == "bubble"], [(False, False), (False, False)])

    def test_sent_and_not_sent(self):
        self.assertEqual(self.kinds([entry("you", "hi")])[-1], "Sent")
        self.assertEqual(self.kinds([entry("you", "hi", state="sending")])[-1], "bubble")
        self.assertEqual(conversation.cells([entry("you", "hi", state="failed", id="7", why="no signal")], [])[-1], ("again", "7", "no signal"))

    def test_a_note_is_no_bubble_and_a_picture_is_one_of_its_own(self):
        self.assertEqual(self.kinds([entry("note", "Hung up", kind="call"), entry("them", "file:///a.jpg", 1)])[1:], ["Hung up", "picture"])

    def test_the_call_now(self):
        call = {"number": "+15555550142", "stage": "recording", "heard": "", "since": 0}
        self.assertEqual(self.kinds([], [call]), ["Leaving a message", "bubble"])
        self.assertEqual(self.kinds([entry("you", "hi")], [call])[-2:], ["Leaving a message", "bubble"])       # no "Sent" amid a call


    def test_a_key_stays_with_its_thing(self):
        """So a window can keep what it has drawn: a new one, the same words twice, words that are still growing."""
        def keys(*a):
            return [k for k, _cell in conversation.keyed(*a)]
        before = [entry("you", "ok"), entry("you", "ok", 1)]
        self.assertEqual(len(set(keys(before, []))), 4)
        self.assertEqual(keys(before + [entry("them", "yes", 2)], [])[:3], keys(before, [])[:3])
        calls = [{"number": "+15555550142", "stage": "recording", "heard": heard, "since": 0} for heard in ("", "Hel", "Hello there")]
        self.assertEqual(keys(before, [calls[1]]), keys(before, [calls[2]]))
        self.assertNotIn("Sent", str(keys(before, [calls[0]])))


class Clock(unittest.TestCase):
    def test_as_the_desktops_bar_has_it(self):
        path = os.path.join(os.environ["XDG_CONFIG_HOME"], "kdeglobals")
        for words, shown in ("[Locale]\nTimeFormat=h:mm ap\n", "2:05 PM"), ("[Locale]\nTimeFormat=HH:mm\n", "14:05"), ("[Other]\n", "14:05"):
            with open(path, "w") as f:
                f.write(words)
            clock.CLOCK.look()
            self.assertEqual(history.clock(NOON.replace(hour=14, minute=5)), shown)
        os.remove(path)


class Listing(unittest.TestCase):
    def setUp(self):
        self.people = contacts.Contacts(os.path.join(tempfile.mkdtemp(), "contacts.json"))
        self.people.seen([ANN, BOB])
        self.people.edit(BOB, {"name": "Bob Sample"})
        self.talks = [(ANN, [entry("them", "about the boat")]), (BOB, [entry("you", "see you", number=BOB)])]

    def rows(self, **more):
        return listing.rows(self.people, self.talks, **more)

    def test_order(self):
        self.assertEqual([r[0] for r in self.rows()], [ANN, BOB])
        self.assertEqual([r[0] for r in self.rows(order="name")], [BOB, ANN])                 # names before bare numbers
        self.assertEqual([r[:3] for r in self.rows(callers=[BOB])][0], (BOB, "Calling now", None))

    def test_words(self):
        self.assertEqual(self.rows()[1][1:], ("You: see you", "12:00", False, "Bob Sample"))
        self.people.block(BOB, True)
        self.assertEqual(self.rows()[1][1], "Blocked")

    def test_search(self):
        self.assertEqual([r[0] for r in self.rows(search="bob")], [BOB])
        self.assertEqual([r[0] for r in self.rows(search="BOAT")], [ANN])
        self.assertEqual([r[0] for r in self.rows(search="0143")], ["0143", BOB])
        self.assertEqual(self.rows(search="nobody"), [])

    def test_a_new_number(self):
        self.assertEqual(self.rows(search="555 555 0199"), [(NEW, "New message", None, True, None)])
        self.assertEqual([r[3] for r in self.rows(search="5555550142")], [False])
        self.assertEqual([listing.typed_number(t) for t in ("12", "Ann", "+1 555 555 0199")], [None, None, NEW])


class NoToolkit(unittest.TestCase):
    def test_these_load_no_window_toolkit(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); from doormanlib import conversation, listing; "
                "print([m for m in sys.modules if m.startswith('gi.repository.') and m[14:] in ('Gtk', 'Gdk', 'Adw') or m == 'PySide6'])")
        out = subprocess.run([sys.executable, "-c", code, os.path.join(HERE, "..")], capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.strip(), "[]")


if __name__ == "__main__":
    unittest.main()
