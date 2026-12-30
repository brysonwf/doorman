# SPDX-License-Identifier: GPL-2.0-or-later
"""How big the window opens: one screen of a Surface Duo on the phone's own panel, both screens side by side on a monitor. Over both panels
KWin's script packaging/two-panels lays it. One page or two is the QML's part and follows the width; the frame is KWin's."""
from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtGui import QGuiApplication

PANEL = 508, 714            # one screen of a Surface Duo 2, in points: 1344 x 1892 pixels at scale 2.65


def own_screen(screen):
    """The phone's own panel, not a monitor plugged into it."""
    return screen.name().startswith(("DSI", "eDP"))


def wide(screen):
    """Room for both screens?"""
    room = screen.geometry()
    return not own_screen(screen) and room.width() >= 2 * PANEL[0] and room.height() >= PANEL[1]


def both():
    """The phone's own two screens side by side, and no monitor."""
    screens = QGuiApplication.screens()
    rooms = sorted((s.geometry() for s in screens if own_screen(s)), key=lambda r: r.x())
    return len(rooms) == 2 == len(screens) and rooms[0].y() == rooms[1].y() and abs(rooms[0].x() + rooms[0].width() - rooms[1].x()) < 2


def size(screen):
    return (2 * PANEL[0], PANEL[1]) if screen and wide(screen) else PANEL


def expected():
    """The monitor it will open on: a window cannot know, but one plugged into the phone is the main desktop."""
    screens = QGuiApplication.screens()
    return next((s for s in screens if wide(s)), screens[0] if screens else None)


class Layout(QObject):
    """Every opening as big as the first one; after that its size is the owner's."""
    def __init__(self, window):
        super().__init__(window)
        self.window, self.opening, self.tries = window, True, 0
        self.timer = QTimer(self, interval=300, singleShot=True)       # it can touch the wrong screen for a moment: wait until it has settled
        self.timer.timeout.connect(self.settled)
        self.as_new()
        window.screenChanged.connect(lambda *_: self.timer.start())
        window.visibleChanged.connect(lambda *_: self.timer.start())

    def as_new(self):
        """Hidden, before it opens."""
        self.opening, self.tries = True, 0
        self.window.setWindowState(Qt.WindowState.WindowNoState)
        self.window.resize(*size(expected()))

    def settled(self):
        window, screen = self.window, self.window.screen()
        if not window.isVisible() or not screen:
            return
        if own_screen(screen) and window.width() > PANEL[0] and not both():           # no room for two
            window.resize(*PANEL)
        elif self.opening and self.tries < 2 and wide(screen) and window.width() < size(screen)[0] - 20:
            self.again(size(screen))
            return
        self.opening = False

    def again(self, big):
        """KWin tells a new window the limits of the screen used last. Was that the phone's own, and the window then came up on the
        monitor, it is as small as the phone. Its next opening is measured by the monitor, for that is the screen used last now."""
        self.tries += 1
        self.window.hide()
        self.window.resize(*big)
        self.window.show()
