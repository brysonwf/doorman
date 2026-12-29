#!/usr/bin/env python3
"""doorman-window: reading calls.log into chat items, and (with GTK 4 + libadwaita + xvfb-run) drawing the window.
Run: python3 test/test_window.py"""
import os, shutil, subprocess, sys, tempfile, unittest, unittest.mock
from datetime import datetime, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from doormanlib import contacts, history, mms, talkback


class HistoryTest(unittest.TestCase):
    def test_items(self):
        self.assertEqual(history.items("left a message (14 s)", "Call me back"), [("them", "Call me back")])
        self.assertEqual(history.items("left a message (9 s)", "msg-1.wav"), [("them", "Voice message, 9 s (no text)")])
        self.assertEqual(history.items("you picked up during the message (pressed 1)", ""),
                         [("them", "Pressed 1"), ("you", "You picked up")])
        self.assertEqual(history.items("not answered (picked up on the phone, or the caller was gone)", ""),
                         [("note", "Not answered")])

    def test_calls_you_made(self):
        self.assertEqual(history.items("you called (75 s)", ""), [("you", "You called, 1:15")])
        self.assertEqual(history.items("you answered (61 s)", ""), [("note", "Call, 1:01")])
        self.assertEqual(history.items("missed call", ""), [("note", "Missed call")])
        self.assertEqual(history.items("you called, no answer", ""), [("you", "You called, no answer")])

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

    def test_the_carriers_machine_messages_stay_hidden(self):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "texts.log"), "w") as f:
            f.write("2026-12-17 08:00:00\tin\t555\t//VVM:STATUS:st=N;pw=x\n2026-12-17 09:00:00\tin\t555\tHello\n")
        self.assertEqual([e["items"] for e in history.past(d)], [[("them", "Hello")]])
        shutil.rmtree(d)

    def test_what_you_said_to_the_caller_stands_where_you_said_it(self):
        woven = talkback.weave("hello is anyone there oh good bye", [(4, "Back in 5"), (4, "Wait"), (99, "Bye")])
        self.assertEqual(talkback.unweave(woven), [("them", "hello is anyone there"), ("you", "Back in 5"), ("you", "Wait"),
                                                   ("them", "oh good bye"), ("you", "Bye")])
        self.assertEqual(history.items("left a message (9 s)", talkback.weave("", [(0, "Hi")])), [("you", "Hi")])

    def test_one_number_is_one_thread(self):
        self.assertEqual({history.pretty(n) for n in ("+15555550142", "15555550142", "5555550142")}, {"(555) 555-0142"})

    def test_a_silent_message(self):
        self.assertEqual(history.items("left a message (4 s)", "[BLANK_AUDIO]"), [("them", "Voice message, 4 s (no text)")])

    def test_day_labels(self):
        today = datetime(2026, 12, 17).date()
        self.assertEqual(history.day_label(datetime(2026, 12, 17, 8), today), "Today")
        self.assertEqual(history.day_label(datetime(2026, 12, 16, 8), today), "Yesterday")
        self.assertEqual(history.day_label(datetime(2026, 12, 14, 8), today), "Mon Dec 14")
        self.assertEqual(history.day_label(datetime(2025, 3, 1, 8), today), "Mar 1, 2025")

    def test_now_without_doorman_is_empty(self):
        self.assertEqual(history.now("/nonexistent/doorman-call.json"), [])


class ContactsTest(unittest.TestCase):
    def test_threads_newest_first(self):
        at = datetime(2026, 12, 17, 8)
        rows = [("a", 0), ("b", 1), ("c", 1), ("a", 2)]
        out = contacts.threads([{"number": n, "when": at + timedelta(hours=h), "items": [("them", n)]} for n, h in rows])
        self.assertEqual((out[0][0], len(out[0][1]), {n for n, _ in out}), ("a", 2, {"a", "b", "c"}))

    def test_added_by_itself_or_named(self):
        path = os.path.join(tempfile.mkdtemp(), "sub", "contacts.json")
        c = contacts.Contacts(path)
        c.seen(["(555) 555-0142", "unknown", "127", "(555) 555-0111", "(555) 555-0142"])
        self.assertEqual(set(c.people), {"(555) 555-0142", "(555) 555-0111"})
        c.rename("(555) 555-0142", "  The   Marina ")
        c = contacts.Contacts(path)                                       # as after a restart
        c.seen(["(555) 555-0142"])
        self.assertEqual((c.name("(555) 555-0142"), c.named("(555) 555-0142")), ("The Marina", True))
        self.assertFalse(c.named("(555) 555-0111"))
        self.assertEqual(c.listed(), ["(555) 555-0142", "(555) 555-0111"])
        c.rename("(555) 555-0142", "")
        self.assertFalse(c.named("(555) 555-0142"))


    def test_one_number_written_two_ways_is_one_person(self):
        path = os.path.join(tempfile.mkdtemp(), "contacts.json")
        with open(path, "w") as f:
            f.write('{"(555) 555-0142": {"name": "Marina"}, "15555550142": {"auto": true, "blocked": true}, "5550": {"auto": true}}')
        self.assertEqual(contacts.Contacts(path).people, {"(555) 555-0142": {"name": "Marina", "blocked": True}, "5550": {"auto": True}})

    def test_import_block_and_me(self):
        c = contacts.Contacts(os.path.join(tempfile.mkdtemp(), "contacts.json"))
        c.block("(555) 555-0111", True)
        count = c.add_cards("BEGIN:VCARD\r\nFN:Sam\r\n  Rivers\r\nTEL;TYPE=CELL:+1 555-555-0123\r\nitem1.TEL:(555) 555-0111\r\n"
                            "END:VCARD\r\nBEGIN:VCARD\r\nFN:No Number\r\nEND:VCARD\r\n")
        self.assertEqual((count, c.name("(555) 555-0123")), (2, "Sam Rivers"))
        self.assertTrue(c.blocked("(555) 555-0111"))
        c.edit("(555) 555-0123", {"email": " sam@example.com ", "notes": ""})
        c.rename("(555) 555-0123", "Sam")                                  # the other fields stay
        self.assertEqual(c.entry("(555) 555-0123"), {"name": "Sam", "email": "sam@example.com"})
        c.me = "(555) 555-0199"
        self.assertEqual(c.name("(555) 555-0199"), "Me")


class PictureMessageTest(unittest.TestCase):
    def test_parts(self):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "raw"), "wb") as f:
            f.write(b"<smil/>JPEGDATALook at this")
        raw = os.path.join(d, "raw")
        found = mms.parts(os.path.join(d, "pictures"), {"Attachments": [
            ("0", "application/smil", raw, 0, 7), ("1", "image/jpeg", raw, 7, 8),
            ("2", "text/plain;charset=utf-8", raw, 15, 12)]}, "x")
        self.assertEqual(found, [f"file://{d}/pictures/x_1.jpg", "Look at this"])
        with open(f"{d}/pictures/x_1.jpg", "rb") as f:
            self.assertEqual(f.read(), b"JPEGDATA")

    def test_a_picture_that_did_not_go_out_is_told_once(self):
        told, bus = [], unittest.mock.Mock()
        watcher = mms.Watcher(bus, "/nowhere", None, lambda: told.append(1))
        bus.call.reset_mock()
        watcher.changed("/m/1", "status", "sent")
        self.assertEqual(told, [])
        watcher.changed("/m/1", "status", "sending_failed")
        watcher.take("/m/1", {"Status": "sending_failed"})
        self.assertEqual((told, [c.args[1:4] for c in bus.call.call_args_list]), ([1], [("/m/1", mms.MESSAGE, "Delete")]))


@unittest.skipUnless(shutil.which("xvfb-run"), "needs xvfb-run, GTK 4 and libadwaita")
class GtkPartsTest(unittest.TestCase):
    def test_one_setting_changes_the_rest_stays(self):
        from doormanlib import config
        path = os.path.join(tempfile.mkdtemp(), "doorman.conf")
        with open(path, "w") as f:
            f.write("# mine\n[doorman]\nlines = sip\nring_seconds = 9\n")
        config.write(path, "ring_seconds", 30)
        config.write(path, "notify", "")
        cfg = config.load_config(path)
        self.assertEqual((cfg["ring_seconds"], cfg["lines"], cfg["notify"]), ("30", "sip", ""))
        config.write(path, "notify", None)
        self.assertEqual(config.load_config(path)["notify"], "yes")
        with open(path) as f:
            self.assertTrue(f.read().startswith("# mine"))

    def test_dialable(self):
        from doormanlib import texts
        self.assertEqual([texts.dialable(n) for n in ("(555) 555-0142", "+445555550142", "127")],
                         ["+15555550142", "+445555550142", "127"])


class LayoutTest(unittest.TestCase):
    def test_which_monitor_gets_what(self):
        from types import SimpleNamespace as Some
        from doormanlib import layout

        def monitor(name, width, height, x=0):
            return Some(get_connector=lambda: name, get_geometry=lambda: Some(x=x, y=0, width=width, height=height))
        one, two = (508, 714), (1016, 714)
        for m, size in ((monitor("DSI-1", 508, 714), one), (monitor("DP-1", 3840, 2160), two), (monitor("DP-1", 1920, 1080), two),
                        (monitor("DP-1", 800, 600), one)):
            self.assertEqual((layout.wide(m), layout.Layout.size(None, m)), (size == two, size), m.get_geometry())

        for places, spans in (((("DSI-2", 507), ("DSI-1", 0)), True), ((("DSI-1", 0),), False), ((("DSI-1", 6000), ("DSI-2", 7000)), False),
                              ((("DSI-1", 0), ("DSI-2", 507), ("DP-1", 1014)), False)):
            shown = [monitor(name, 507, 714, x) for name, x in places]
            self.assertEqual(layout.both(Some(get_monitors=lambda shown=shown: shown)), spans, places)


@unittest.skipUnless(shutil.which("xvfb-run"), "needs xvfb-run, GTK 4 and libadwaita")
class WindowTest(unittest.TestCase):
    def test_window_draws_live_and_idle(self):
        for mode, *more in (["live"], ["idle"], ["settings"], ["contact"], ["idle", "--show", "contacts"], ["idle", "--show", "keypad"]):
            png = os.path.join(tempfile.mkdtemp(), f"{mode}.png")
            env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
            subprocess.run(["sh", os.path.join(HERE, "..", "tools", "window-demo.sh"), png, mode, *more], env=env,
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
            self.assertGreater(os.path.getsize(png), 10000)

    def test_using_it(self):
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
        for screen in "1280x1024x24", "508x714x24":                   # a monitor: both pages. A phone's screen: one at a time
            with self.subTest(screen):
                self.use(env, "xvfb-run", "-a", "-s", f"-screen 0 {screen}")

    @unittest.skipUnless(os.environ.get("WAYLAND_DISPLAY"), "needs a Wayland display (WSL has one)")
    def test_using_it_without_x11(self):
        there = os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), os.environ["WAYLAND_DISPLAY"])
        env = {k: v for k, v in os.environ.items() if k != "DISPLAY"}
        self.use(env | {"WAYLAND_DISPLAY": there, "GDK_BACKEND": "wayland"})

    def use(self, env, *display):
        env |= {"XDG_RUNTIME_DIR": tempfile.mkdtemp(), "ADW_DISABLE_PORTAL": "1", "GDK_DEBUG": "no-portals"}
        done = subprocess.run([*display, "dbus-run-session", "--", "python3",
                               os.path.join(HERE, "use_window.py")], env=env, capture_output=True, text=True, timeout=90)
        self.assertIn("all good", done.stdout, done.stdout + done.stderr)

    def test_the_window_moves_to_the_screen_in_use(self):
        d = tempfile.mkdtemp()
        conf = os.path.join(d, "doorman.conf")
        with open(conf, "w") as f:
            f.write(f"[doorman]\nmessages = {d}\n")
        with open(os.path.join(HERE, "two-screens.sh")) as f:
            script = f.read()
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")} | {"XDG_RUNTIME_DIR": d}
        out = subprocess.run(["dbus-run-session", "sh", "-c", script, "sh", os.path.join(HERE, "..", "doorman-window"), conf],
                             env=env, capture_output=True, text=True, timeout=60).stdout.split()
        said = [w for w in out if w.split(":")[0] in ("first", "second", "again")]
        self.assertEqual(said, ["first:gone", "second:there", "again:joined"])
        self.assertEqual([w for w in out if w.startswith("ready")], ["ready:waits", "ready:left-it", "ready:took-over"])


if __name__ == "__main__":
    unittest.main()
