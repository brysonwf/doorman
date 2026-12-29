# SPDX-License-Identifier: GPL-2.0-or-later
"""What you sent and the history (texts.log) does not have yet. A message is in its conversation the moment you send it; the modem works
on it meanwhile, one after the other. One that did not get out stays, to be tried again. Kept in unsent.json: no message is lost, not
even when the phone goes off."""
import json, os, time
from datetime import datetime
from . import history, mms, texts
from .util import log

SENDING, SENT, FAILED = "sending", "sent", "failed"
LATE = 20                       # seconds: Doorman itself writes a sent text into the history; if it does not run, the window does


class Outbox:
    def __init__(self, messages, changed, send_text=None, send_picture=None):
        """changed(): draw again."""
        self.messages, self.changed, self.busy = messages, changed, set()
        self.send_text, self.send_picture = send_text or texts.send, send_picture or mms.send
        self.path = os.path.join(messages, "unsent.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                self.items = json.load(f)
        except (OSError, ValueError):
            self.items = []
        for item in self.items:                       # the window ended in the middle of it: nobody knows, so its owner decides
            if item["state"] == SENDING:              # a picture handed over goes on without us; Doorman says so if it fails
                item.update(state=SENT if item.get("handed") else FAILED, done=item["at"])
        self.last = max((i["id"] for i in self.items), default=0)

    def save(self):
        new = self.path + ".new"
        with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(self.items, f, ensure_ascii=False)
        os.replace(new, self.path)

    def add(self, number, text):
        """text: words, or a picture's file:// address."""
        self.last += 1
        self.items.append({"id": self.last, "number": number, "text": text, "at": time.time(), "state": SENDING})
        self.save()
        self.next()

    def again(self, ident):
        for item in self.items:
            if item["id"] == ident and item["state"] == FAILED:
                item.update(state=SENDING, at=time.time(), handed=False)
                self.items.append(self.items.pop(self.items.index(item)))            # it is the newest now
                self.save()
                self.changed()
                return self.next()

    def next(self):
        """The next text, and the next picture: a picture can take long and holds up no text."""
        for pictures in (False, True):
            of_kind = [i for i in self.items if i["state"] == SENDING and i["text"].startswith("file://") is pictures]
            if of_kind and not any(i["id"] in self.busy for i in of_kind):
                self.hand_over(of_kind[0], pictures)

    def hand_over(self, item, picture):
        self.busy.add(item["id"])

        def done(trouble):
            if item["id"] not in self.busy:            # answered already
                return
            self.busy.discard(item["id"])
            item.update(state=FAILED if trouble else SENT, done=time.time(), why=trouble or "")
            self.save()
            if trouble:
                log(f"not sent: {trouble}")
            self.changed()
            self.next()

        def handed():
            item["handed"] = True
            self.save()
        if picture:
            self.send_picture(item["number"], item["text"].removeprefix("file://"), done, handed)
        else:
            self.send_text(item["number"], item["text"], done)

    def entries(self):
        """As history.past gives them, for those the history does not have yet."""
        if not self.items:
            return []
        self.settle()
        return [{"when": datetime.fromtimestamp(i["at"]), "number": i["number"], "kind": "text", "items": [("you", i["text"])],
                 "state": i["state"], "id": i["id"], "why": i.get("why", "")} for i in self.items]

    def settle(self):
        """The ones that are in the history by now go from here."""
        known = [e for e in history.texts(self.messages) if e["items"][0][0] == "you"]
        for item in [i for i in self.items if i["state"] == SENT]:
            text = " ".join(item["text"].split())
            found = next((e for e in known if e["items"][0][1] == text and e["number"] == history.pretty(texts.dialable(item["number"]))
                          and e["when"].timestamp() >= int(item["at"])), None)
            if found:
                known.remove(found)
            elif text.startswith("file://") or time.time() - item["done"] > LATE:       # nobody else writes these down
                texts.write(self.messages, "out", texts.dialable(item["number"]), item["text"], datetime.fromtimestamp(item["at"]))
            else:
                continue
            self.items.remove(item)
            self.save()
