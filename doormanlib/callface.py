# SPDX-License-Identifier: GPL-2.0-or-later
"""The calls as the window's bar shows them: your own (answer, mute, keypad, speaker, hang up, a second one), and one that Doorman has
taken, with the button to pick it up."""
from PySide6.QtCore import QObject, Property, Signal, Slot
from . import history, ownerscall, state

NONE = {"path": None, "words": "", "ringing": False, "on": False, "second": None, "number": None}


class CallFace(QObject):
    changed = Signal()
    said = Signal(str)

    def __init__(self, phone, name, parent=None):
        super().__init__(parent)
        self.phone, self.name, self.call, self.sounding = phone, name, NONE, None
        self.held, self.stage, self.picking = False, "", False
        self.shown = None

    def look(self, current):
        """current: Doorman's calls. Returns the number of a call that is the owner's own, or None."""
        self.call = ownerscall.view(self.phone, self.name, bool(current)) or NONE
        if self.call["on"] and self.sounding != self.call["path"]:
            self.phone.audio(True)
        self.sounding = self.call["path"] if self.call["on"] else self.sounding if self.call["path"] else None
        return self.call["number"]

    def told(self, current, stage):
        """The rest of it, once it is known whose conversation is open."""
        self.held, self.stage, self.picking = bool(current), stage, state.picking_up()
        now = (self.call, self.held, self.stage, self.picking, self.phone.muted, self.phone.loud)
        if now != self.shown:
            self.shown = now
            self.changed.emit()

    @Slot()
    def answer(self):
        self.phone.answer(self.call["path"])

    @Slot()
    def hangUp(self):                                      # noqa: N802
        self.phone.hang_up(self.call["path"])

    @Slot()
    def hangUpOther(self):                                 # noqa: N802
        if self.call["second"]:
            self.phone.hang_up(self.call["second"]["path"])

    @Slot()
    def swap(self):
        self.phone.swap()

    @Slot(bool)
    def mute(self, on):
        self.phone.mute(on)
        self.told(history.now(), self.stage)

    @Slot(bool)
    def speaker(self, on):
        self.phone.speaker(on)
        self.told(history.now(), self.stage)

    @Slot(str)
    def key(self, key):
        self.phone.key(self.call["path"], key)

    @Slot()
    def pickUp(self):                                      # noqa: N802
        state.pick_up()
        self.said.emit("Picking up: talk on the phone now")
        self.told(history.now(), self.stage)

    def _second(self, what):
        return self.call["second"][what] if self.call["second"] else ""

    mine = Property(bool, lambda self: bool(self.call["path"]), notify=changed)
    words = Property(str, lambda self: self.call["words"], notify=changed)
    ringing = Property(bool, lambda self: self.call["ringing"], notify=changed)
    on = Property(bool, lambda self: self.call["on"], notify=changed)
    muted = Property(bool, lambda self: self.phone.muted, notify=changed)
    loud = Property(bool, lambda self: self.phone.loud, notify=changed)
    second = Property(str, lambda self: self._second("words"), notify=changed)
    swapWords = Property(str, lambda self: self._second("swap"), notify=changed)
    doormans = Property(bool, lambda self: self.held, notify=changed)
    stageWords = Property(str, lambda self: self.stage, notify=changed)
    pickingUp = Property(bool, lambda self: self.picking, notify=changed)
