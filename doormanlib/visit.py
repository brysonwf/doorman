# SPDX-License-Identifier: GPL-2.0-or-later
"""A window that a call opened, not you, goes away again after the call, so that only the tray icon is left. Touch it or type in it,
and it is yours: then it stays."""
from PySide6.QtCore import QEvent, QObject, QTimer

LINGER = 5000    # ms after the call: time to read the last words
YOURS = QEvent.Type.TouchBegin, QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress


class Visit(QObject):
    def __init__(self, view, leave, calling):
        """leave(): close the window. calling(): is somebody on the line?"""
        super().__init__(view)
        self.view, self.leave, self.calling, self.on = view, leave, calling, False

    def begin(self, was_open):
        """The window comes up for a call. One that was open already stays."""
        if not self.on and not was_open:
            self.on = True
            self.view.installEventFilter(self)             # only now: else every event of the window would go through here
        self.over()                                        # the caller may have gone already

    def stay(self):
        if self.on:
            self.on = False
            self.view.removeEventFilter(self)

    def eventFilter(self, _view, event):                   # noqa: N802
        if event.type() in YOURS:
            QTimer.singleShot(0, self.stay)
        return False

    def over(self):
        QTimer.singleShot(LINGER, self._leave)

    def _leave(self):
        if self.on and not self.calling():
            self.leave()
