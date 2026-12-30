#!/usr/bin/env python3
"""What the window decides, without a window: doormanlib/state.py and ownerscall.py."""
import os, subprocess, sys, tempfile, time, unittest
from datetime import datetime
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from doormanlib import config, contacts, options, ownerscall, state
from doormanlib.phone import ACTIVE, RINGING_IN, WAITING

ANN, BOB = "(555) 555-0142", "(555) 555-0143"
CALL = {"number": "+15555550143", "stage": "recording", "heard": "", "since": time.time() - 65}


class Box:
    """An outbox that sends nothing."""
    def __init__(self):
        self.items = []

    def entries(self):
        return [{"when": datetime.now(), "number": n, "kind": "text", "items": [("you", t)], "state": "sending", "id": 1} for n, t in self.items]

    def add(self, number, text):
        self.items.append((number, text))


class Look(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        with open(f"{self.dir}/texts.log", "w", encoding="utf-8") as f:
            f.write("2026-12-28 10:00:00\tin\t+15555550143\thello\n2026-12-28 11:00:00\tin\t+15555550142\tboat?\n")
        self.phone, self.box = mock.Mock(own=None), Box()
        self.state = state.State(self.dir, contacts.Contacts(f"{self.dir}/contacts.json"), self.phone, self.box)

    def test_opens_at_the_newest_and_then_rests(self):
        self.assertEqual(self.state.look([], None), [state.DRAW])
        self.assertEqual(self.state.number, ANN)
        self.state.look([], None)                                                         # it wrote the new contacts down itself
        self.assertEqual(self.state.look([], None), [])

    def test_a_new_text_draws_and_leaves_you_where_you_are(self):
        self.state.look([], None)
        with open(f"{self.dir}/texts.log", "a", encoding="utf-8") as f:
            f.write("2026-12-28 12:00:00\tin\t+15555550143\tstill there?\n")
        self.assertEqual(self.state.look([], None), [state.DRAW])
        self.assertEqual((self.state.number, self.state.talks[0][0]), (ANN, BOB))

    def test_a_call_takes_over_once_and_ends_once(self):
        self.state.look([], None)
        self.assertEqual(self.state.look([], BOB), [state.CALL, state.DRAW])
        self.assertEqual((self.state.number, self.state.calling), (BOB, True))
        self.state.number, self.state.seen = ANN, None                                    # the owner looks elsewhere during it
        self.assertEqual(self.state.look([], BOB), [state.CALL, state.DRAW])
        self.state.seen = None
        self.assertEqual(self.state.look([], BOB), [state.DRAW])
        self.assertEqual(self.state.look([], None), [state.OVER, state.DRAW])
        self.assertFalse(self.state.calling)

    def test_words_go_to_the_caller_on_the_line_or_out_as_a_text(self):
        self.state.look([CALL], None)
        self.assertIn("Leaving a message · 1:05 · type, and Doorman says it", self.state.stage([CALL]))
        with mock.patch.object(state.history, "now", lambda: [CALL]), mock.patch.object(state.talkback, "ask") as ask:
            self.assertFalse(self.state.send("one moment", print))
            ask.assert_called_once_with(BOB, "one moment", print)
        with mock.patch.object(state.history, "now", lambda: []):
            self.assertTrue(self.state.send("hi", print))
        self.state.sent_one()
        self.assertEqual(self.box.items, [(BOB, "hi")])
        self.assertEqual(self.state.keyed([])[-1][1][1], "hi")


class Links(unittest.TestCase):
    def test_links(self):
        for word, wanted in (("tel:+15555550142", ("open", ANN)), ("sms:5555550142?body=x", ("open", ANN)), ("dial:5555550142", ("dial", ANN)),
                             ("show:keypad", ("keypad", None)), ("show:contacts", ("contacts", None)), ("show:messages", ("recent", None)),
                             ("settings:1", ("settings", None)), ("call:now", None), ("tel:", None)):
            self.assertEqual(state.link(word), wanted, word)


class Drafts(unittest.TestCase):
    def test_the_underlined_word_goes_along_and_comes_back_once(self):
        now = [10.0]
        draft = state.Draft(lambda: now[0])
        draft.half = "boat"
        self.assertEqual(draft.words("the  is", 4), "the boat is")
        draft.sent()
        self.assertTrue(draft.leftover("boat "))
        self.assertFalse(draft.leftover("boat"))                                          # typed again: it stays
        draft.half = "late"
        draft.sent()
        now[0] += 1
        self.assertFalse(draft.leftover("late"))


class OwnersCall(unittest.TestCase):
    def view(self, *calls, held=False):
        shown = [(f"/{i}", dict(c, since=time.time() - 5)) for i, c in enumerate(calls)]
        phone = mock.Mock(current=lambda: shown[0] if shown else (None, None), other=lambda _p: shown[1] if shown[1:] else (None, None))
        return ownerscall.view(phone, lambda n: "Ann" if n == ANN else n, held)

    def test_which_call_and_which_buttons(self):
        ann, bob = ({"number": n, "outgoing": False} for n in ("5555550142", "5555550143"))
        self.assertIsNone(self.view())
        self.assertIsNone(self.view(dict(ann, state=RINGING_IN), held=True))               # Doorman has that one
        ringing = self.view(dict(ann, state=RINGING_IN))
        self.assertEqual((ringing["words"], ringing["ringing"], ringing["on"]), ("Ann · Calls you", True, False))
        two = self.view(dict(ann, state=ACTIVE), dict(bob, state=WAITING))
        self.assertEqual((two["number"], two["words"], two["on"]), (ANN, "Ann · 0:05", True))
        self.assertEqual(two["second"], {"path": "/1", "words": f"{BOB} calls you", "swap": "Hold and answer"})
        self.assertEqual(self.view(dict(ann, state=ACTIVE), dict(bob, state=5))["second"]["swap"], "Switch")


class Head(unittest.TestCase):
    def test_who_it_is(self):
        people = contacts.Contacts(os.path.join(tempfile.mkdtemp(), "contacts.json"))
        people.seen([ANN])
        self.assertEqual([contacts.head(people, n)["name"] for n in (None, ANN, "unknown")], ["Doorman", "Add name", people.name("unknown")])
        self.assertEqual([contacts.head(people, n)["real"] for n in (None, ANN, "unknown")], [False, True, False])
        people.edit(ANN, {"name": "Ann", "email": "ann@example.com"})
        self.assertEqual(contacts.head(people, ANN),
                         {"name": "Ann", "number": ANN, "known": True, "real": True, "email": "ann@example.com", "address": ""})


class Settings(unittest.TestCase):
    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(), "doorman.conf")
        self.timers = {}
        self.options = options.Options(self.path, self.later, self.timers.pop)

    def later(self, _ms, fn):
        self.timers[len(self.timers) + 1] = fn
        return len(self.timers)

    def test_a_row_of_clicks_is_one_restart(self):
        for seconds in (1, 2, 3):
            self.options.number("answer_seconds", seconds)
        self.options.notify(False)
        cfg = config.load_config(self.path)
        self.assertEqual((cfg["answer_seconds"], cfg["notify"], cfg["live_notify"], len(self.timers)), ("3", "", "", 1))
        self.options.notify(True)
        self.assertTrue(config.load_config(self.path)["live_notify"])

    def test_never_amid_a_call(self):
        for calls, starts in (([CALL], 0), ([], 1)):
            with mock.patch.object(options.history, "now", lambda calls=calls: calls), mock.patch.object(options.subprocess, "Popen") as popen:
                self.options.restart()
                self.assertEqual(popen.call_count, starts)

    def test_contacts_from_a_file(self):
        cards = os.path.join(os.path.dirname(self.path), "a.vcf")
        with open(cards, "w", encoding="utf-8") as f:
            f.write("BEGIN:VCARD\nFN:Bob Sample\nTEL:+15555550143\nEND:VCARD\n")
        self.assertEqual(self.options.take_cards(cards), "1 numbers added")
        self.assertTrue(self.options.take_cards("/none.vcf").startswith("Not imported"))


class NoToolkit(unittest.TestCase):
    def test_these_load_no_window_toolkit(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); from doormanlib import options, ownerscall, state; "
                "print([m for m in sys.modules if m.startswith('gi.repository.') and m[14:] in ('Gtk', 'Gdk', 'Adw') or m == 'PySide6'])")
        out = subprocess.run([sys.executable, "-c", code, os.path.join(HERE, "..")], capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.strip(), "[]")


if __name__ == "__main__":
    unittest.main()
