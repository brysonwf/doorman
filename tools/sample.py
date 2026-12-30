# SPDX-License-Identifier: GPL-2.0-or-later
"""Made-up people, calls and texts (555 numbers) for tests and pictures. The modem is pretended: nothing is called or sent."""
import json, os, tempfile, time
from datetime import datetime, timedelta

SAM, DENTIST, MARINA = "(555) 555-0123", "(555) 555-0142", "(555) 555-0177"
PEOPLE = {SAM: {"name": "Sam Rivers", "email": "sam@example.com", "address": "12 Harbor Street, Sampletown"}, DENTIST: {"name": "Dentist"}}
HEARD = "Hey, it's the marina, your slip paperwork is ready, you can come by any time after two"


def plain(number):
    return "+1" + "".join(c for c in number if c.isdigit())


def folder(people=None, texts=None, calls=None):
    """A folder with doorman.conf and all it names. texts, calls: [(minutes ago, ...)]."""
    home = tempfile.mkdtemp()
    now = datetime.now().replace(hour=15, minute=0, second=0) if texts is None else datetime.now()

    def lines(name, rows):
        with open(os.path.join(home, name), "w", encoding="utf-8") as f:
            for ago, *parts in sorted(rows, reverse=True):
                f.write("\t".join([f"{now - timedelta(minutes=ago):%Y-%m-%d %H:%M:%S}", *parts]) + "\n")
    lines("texts.log", TEXTS if texts is None else texts)
    lines("calls.log", CALLS if calls is None else calls)
    with open(os.path.join(home, "contacts.json"), "w", encoding="utf-8") as f:
        json.dump(PEOPLE if people is None else people, f)
    with open(os.path.join(home, "doorman.conf"), "w", encoding="utf-8") as f:
        f.write(f"[doorman]\nmessages = {home}\n")
    return home


TEXTS = [(70, "in", plain(SAM), "Running 10 min late, sorry!"), (68, "out", plain(SAM), "No problem, see you soon"),
         (67, "in", plain(SAM), "Great"), (66, "in", plain(SAM), "I will bring the boat keys 🚤"),
         (65, "in", plain(SAM), "Liked “No problem, see you soon”"), (64, "out", plain(SAM), "❤️ to “I will bring the boat keys 🚤”")]
CALLS = [(1500, "modem", plain(DENTIST), "left a message (14 s)",
          "Hi, this is the dentist's office confirming your appointment Thursday at 10. Call us back if you need to move it."),
         (1400, "modem", "+15555550199", "hung up during the greeting", ""),
         (300, "sip", plain(SAM), "you picked up during the message (pressed 1)", ""),
         (250, "modem", plain(MARINA), "left a message (9 s)", "msg-1.wav"),
         (120, "modem", "+15555550160", "not answered (picked up on the phone, or the caller was gone)", "")]


def live(path, number="+15555550188", stage="recording"):
    """Doorman has a caller on the line. number None: nobody any more."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"calls": [{"number": number, "line": "modem", "stage": stage, "since": time.time() - 12,
                              "heard": HEARD + " ⟦Great, I will be there at three⟧ perfect, see you then"}] if number else []}, f)


class Modem:
    """In the place of a phone.Phone's modem: notes what is asked, and its calls do what they are told."""
    def __init__(self, phone, look):
        self.phone, self.look, self.asked = phone, look, []
        phone.dial = lambda number: self.do("dial", number)
        phone.when_ready = lambda then: then()
        for what in ("answer", "hang_up", "mute", "speaker", "audio", "key", "swap"):
            setattr(phone, what, lambda *a, what=what: self.do(what, *a))

    def do(self, what, *args):
        self.asked.append((what, *args))
        call = self.phone.calls.get(args[0]) if args and what in ("answer", "hang_up") else None
        if what in ("mute", "speaker"):
            setattr(self.phone, "muted" if what == "mute" else "loud", args[0])
        elif what == "answer" and call:
            call["state"] = 4
        elif what == "hang_up":
            self.phone.calls.pop(args[0], None)
        if what != "audio":
            self.look()

    def call(self, state, number=SAM, path="/call", outgoing=False):
        self.phone.calls[path] = {"number": plain(number), "outgoing": outgoing, "since": time.time() - 65, "state": state}
        self.look()
