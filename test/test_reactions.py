#!/usr/bin/env python3
"""Reaction texts become an emoji on the message. Run: python3 test/test_reactions.py"""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from doormanlib import reactions

ME, THEM = "you", "them"
UP, HEART, PARTY = "\U0001f44d", "\u2764\ufe0f", "\U0001f389"


def talk(*said, number="(555) 555-0142"):
    return [{"when": i, "number": number, "kind": "text", "items": [s]} for i, s in enumerate(said)]


def seen(entries):
    return [(e["items"][0][1], [m[1] for m in e.get("marks", [])]) for e in reactions.fold(entries)]


class Reactions(unittest.TestCase):
    def test_iphone(self):
        self.assertEqual(seen(talk((ME, "See you at 5"), (THEM, "Liked \u201cSee you at 5\u201d"))), [("See you at 5", [UP])])
        for text, emoji in (("Loved \u201cHi\u201d", HEART), ('Laughed at "Hi"', "\U0001f602"), ("Emphasized \u201cHi\u201d", "\u203c\ufe0f"),
                            ("Questioned \u201cHi\u201d", "\u2753"), ("Disliked \u201cHi\u201d", "\U0001f44e"),
                            (f"Reacted {PARTY} to \u201cHi\u201d", PARTY)):
            self.assertEqual(seen(talk((ME, "Hi"), (THEM, text))), [("Hi", [emoji])], text)

    def test_google_messages(self):
        for emoji in (UP, HEART, "\U0001f468\u200d\U0001f469\u200d\U0001f467", "\U0001f44d\U0001f3fd", "1\ufe0f\u20e3", "\u2139\ufe0f"):
            text = f"\u200a\u200b{emoji}\u200b to \u201c\u200aSee you at 5\u200a\u201d\u200a\u200a"
            self.assertEqual(seen(talk((ME, "See you at 5"), (THEM, text))), [("See you at 5", [emoji])])

    def test_taken_back_and_changed(self):
        start = [(ME, "Hi"), (THEM, "Liked \u201cHi\u201d")]
        self.assertEqual(seen(talk(*start, (THEM, "Removed a like from \u201cHi\u201d"))), [("Hi", [])])
        self.assertEqual(seen(talk(*start, (THEM, "Loved \u201cHi\u201d"))), [("Hi", [HEART])])
        self.assertEqual(seen(talk(*start, (THEM, "Removed a heart from \u201cGone\u201d"))), [("Hi", [UP])])

    def test_the_right_message(self):
        long = "I will be there at five, do not wait with dinner, it can be late"
        self.assertEqual(seen(talk((ME, long), (ME, "ok"), (THEM, "Liked \u201cI will be there at five\u2026\u201d"))),
                         [(long, [UP]), ("ok", [])])
        self.assertEqual(seen(talk((ME, "ok"), (THEM, "ok"), (THEM, "Liked \u201cok\u201d"))), [("ok", [UP]), ("ok", [])])
        self.assertEqual(seen(talk((ME, "He said \u201cno\u201d, it\u2019s fine"), (THEM, "Liked \u201cHe said \"no\", it's fine\u201d")))[0][1], [UP])
        self.assertEqual(seen(talk((ME, "file:///a.jpg"), (THEM, "Loved an image"))), [("file:///a.jpg", [HEART])])
        other = talk((ME, "Hi"), number="(555) 555-0111") + talk((THEM, "Liked \u201cHi\u201d"))
        self.assertEqual(seen(other), [("Hi", []), (f"{UP} to \u201cHi\u201d", [])])

    def test_not_there_any_more(self):
        self.assertEqual(seen(talk((THEM, f"Liked \u201c{'word ' * 30}\u201d")))[0][0], f"{UP} to \u201cword word word word word word wo\u2026\u201d")

    def test_ordinary_texts_stay(self):
        for text in ("Liked it a lot", "Loved \u201cDune\u201d, you should see it", "I loved \u201cDune\u201d", "Going to \u201cDune\u201d",
                     "5 to \u201cten\u201d", "Removed a tree", ""):
            self.assertEqual(seen(talk((ME, "Dune"), (THEM, text))), [("Dune", []), (text, [])], text)

    def test_notification(self):
        self.assertEqual(reactions.notice("Liked \u201cSee you at 5\u201d"), f"{UP} to \u201cSee you at 5\u201d")
        self.assertIsNone(reactions.notice("Removed a like from \u201cHi\u201d"))
        self.assertEqual(reactions.notice("Hello"), "Hello")


if __name__ == "__main__":
    unittest.main()
