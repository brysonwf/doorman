# SPDX-License-Identifier: GPL-2.0-or-later
"""What the window's QML files ask and tell: the list, the open conversation, who it is with, what is typed. The thinking is done in
files without any window toolkit: state, listing, conversation, contacts."""
import os
from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QImageReader
from . import callface, config, contacts, conversation, history, listing, outbox, phone, settingsface, state, texts
from .rowmodel import RowModel

ROWS = "number", "name", "below", "side", "new", "known"
CELLS = "key", "kind", "words", "side", "up", "down", "signs", "wide", "high", "ident"
FIELDS = "name", "email", "address", "notes"


def cell(key, what):
    """One thing of conversation.cells() as the QML has it."""
    out = dict.fromkeys(CELLS, "") | {"key": key, "kind": what[0], "words": what[1], "up": False, "down": False, "wide": 0, "high": 0, "ident": 0}
    if what[0] == "label":
        out["side"] = what[2]
    elif what[0] == "again":
        out.update(words=what[2], ident=what[1])
    else:
        _kind, words, side, up, down, marks = what
        out.update(side=side, up=up, down=down, signs=" ".join(dict.fromkeys(sign for _who, sign in marks)))
        if what[0] == "picture":
            size = QImageReader(words.removeprefix("file://")).size()
            if size.isValid():
                out.update(wide=size.width(), high=size.height())
            else:                                          # a film, a sound, or a file that is gone
                out.update(kind="bubble", words="Attachment: " + words.rsplit("/", 1)[-1])
    return out


class Backend(QObject):
    turned = Signal()                                      # another conversation is open, or something about its owner has changed
    ordered = Signal()
    said = Signal(str)                                     # a line at the bottom of the window, for a moment
    back = Signal(str)                                     # words that could not be said: back into the box
    calling = Signal()                                     # someone calls: show that conversation
    over = Signal()                                        # the last call has ended
    sent = Signal()

    def __init__(self, messages, conf, parent=None):
        super().__init__(parent)
        self.conf, self.words, self.order_ = conf, "", config.load_config(conf)["sort"]
        self.order_ = self.order_ if self.order_ in listing.ORDERS else "recent"
        self.people = contacts.Contacts(os.path.join(os.path.dirname(conf), "contacts.json"))
        self.outbox = outbox.Outbox(messages, self.redraw)
        self.phone = phone.Phone(self.look)
        self.state = state.State(messages, self.people, self.phone, self.outbox)
        self.call = callface.CallFace(self.phone, self.people.name, self)
        self.call.said.connect(self.said)
        self.settings = settingsface.SettingsFace(conf, self)
        self.draft, self.rows, self.cells = state.Draft(), RowModel(ROWS, self), RowModel(CELLS, self)
        self.finger, self.waiting, self.head, self.open_ = False, False, None, None
        self.clock = QTimer(self, interval=500)
        self.clock.timeout.connect(self.look)

    # ---- twice a second, and whenever something happens ----
    @Slot()
    def look(self):
        current = history.now()
        todo = self.state.look(current, self.call.look(current))
        if self.phone.problem:
            self.said.emit(f"The call did not work: {self.phone.problem}")
            self.phone.problem = None
        self.call.told(current, self.state.stage(current) if current else "")
        if state.DRAW in todo:
            self.draw(current)
        if state.CALL in todo:
            self.calling.emit()
        if state.OVER in todo:
            self.over.emit()

    def redraw(self):
        self.state.seen = None
        self.look()

    def draw(self, current=None):
        current = history.now() if current is None else current
        self.list()
        self.talk(current)
        head = (contacts.head(self.people, self.state.number), self.state.held(current), self.state.number in self.state.callers)
        if head != self.head:
            self.head = head
            self.turned.emit()

    def list(self):
        if self.finger:                                    # nothing moves under a finger: its tap would get lost
            self.waiting = True
            return
        self.rows.take([{"number": number, "name": self.people.name(number), "below": below, "side": side or "", "new": new,
                         "known": self.people.name(number) != number}
                        for number, below, side, new, _name in listing.rows(self.people, self.state.talks, self.words, self.order_,
                                                                            self.state.callers)])

    def talk(self, current):
        """The newest one first: the list in the window is built from the bottom up."""
        lines = [cell(key, what) for key, what in reversed(self.state.keyed(current))]
        same, self.open_ = self.open_ == self.state.number, self.state.number
        (self.cells.take if same else self.cells.anew)(lines)

    @Slot(bool)
    def touched(self, on):
        self.finger = on
        if not on and self.waiting:
            self.waiting = False
            QTimer.singleShot(50, self.list)               # the tap itself comes first

    # ---- the list ----
    @Slot(str)
    def search(self, words):
        self.words = words
        self.finger = False
        self.list()

    @Slot(str)
    def sort(self, order):
        self.order_ = order
        config.write(self.conf, "sort", order)
        self.finger = False
        self.list()
        self.ordered.emit()

    @Slot(str, result=int)
    def rowOf(self, number):                               # noqa: N802
        return self.rows.at(number)

    @Slot(str)
    def open(self, number):
        self.state.number = number
        self.finger = False
        self.draw()

    @Slot(str, result=bool)
    def begin(self, number):
        """To write to this one at once; a new number becomes a contact. False: nobody can be reached there."""
        if not state.real(number):
            return False
        number = history.pretty(texts.dialable(number))
        self.people.add(number)
        self.open(number)
        return True

    @Slot(str, result=str)
    def enter(self, words):
        """Enter in the search box: the number typed there, else the first one found."""
        self.search(words)
        return listing.typed_number(words.strip()) or (self.rows.lines[0]["number"] if words.strip() and self.rows.lines else "")

    # ---- the conversation ----
    @Slot()
    def dial(self):
        self.phone.dial(texts.dialable(self.state.number))

    @Slot(str, int, str, result=bool)
    def canSend(self, text, at, half):                     # noqa: N802
        self.draft.half = half
        return bool(self.draft.words(text, at))

    @Slot(str, result=bool)
    def leftover(self, text):
        """The phone's keyboard hands over the word that has been sent already."""
        return self.draft.leftover(text)

    @Slot(str, int, str, result=bool)
    def send(self, text, at, half):
        """True: gone, the box is free for the next one."""
        self.draft.half = half
        words = self.draft.words(text, at)
        if not words or not state.real(self.state.number):
            return False
        self.draft.sent()

        def done(problem):
            if problem:
                self.said.emit(f"Not sent: {problem}")
                self.back.emit(words)
        if self.state.send(words, done):
            self._on_its_way()
        return True

    @Slot(QUrl)
    def picture(self, file):
        self.outbox.add(self.state.number, "file://" + file.toLocalFile())
        self._on_its_way()

    def _on_its_way(self):
        """The conversation first, the list after the movement."""
        self.state.sent_one()
        self.talk([])
        self.sent.emit()
        QTimer.singleShot(350, self.redraw)

    @Slot(int)
    def again(self, ident):
        self.outbox.again(ident)

    # ---- the contact ----
    @Slot(result="QVariantMap")
    def person(self):
        entry = self.people.entry(self.state.number)
        return {"number": self.state.number, "plain": self.people.name(self.state.number, given=False),
                "blocked": self.people.blocked(self.state.number), **{key: entry.get(key, "") for key in FIELDS}}

    @Slot(str, "QVariantMap")
    def keep(self, number, fields):
        """The page is left: what is typed there stays."""
        self.people.edit(number, {key: str(fields[key]) for key in FIELDS})
        self.redraw()

    @Slot(str, bool)
    def block(self, number, on):
        self.people.block(number, on)
        self.redraw()

    def _head(self, what):
        return self.head[0][what] if self.head else ""

    people_ = Property(QObject, lambda self: self.rows, constant=True)
    chat = Property(QObject, lambda self: self.cells, constant=True)
    line = Property(QObject, lambda self: self.call, constant=True)
    options = Property(QObject, lambda self: self.settings, constant=True)
    order = Property(str, lambda self: self.order_, notify=ordered)
    number = Property(str, lambda self: self.state.number or "", notify=turned)
    name = Property(str, lambda self: self._head("name"), notify=turned)
    known = Property(bool, lambda self: bool(self._head("known")), notify=turned)
    real = Property(bool, lambda self: bool(self._head("real")), notify=turned)
    email = Property(str, lambda self: self._head("email"), notify=turned)
    address = Property(str, lambda self: self._head("address"), notify=turned)
    held = Property(bool, lambda self: bool(self.head and self.head[1]), notify=turned)
    busy = Property(bool, lambda self: bool(self.head and self.head[2]), notify=turned)
