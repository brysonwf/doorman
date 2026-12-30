# SPDX-License-Identifier: GPL-2.0-or-later
"""Doorman's window, made as KDE's own programs are: Qt with Kirigami, its pages in qml/. Closing only hides it: the program stays, so the
next opening is there at once."""
import os, sys, time
from PySide6.QtCore import QObject, QTimer, QUrl, Slot
from PySide6.QtGui import QFontDatabase, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication
from . import backend, layout, single, state, trayicon, visit

APP = "app.doorman.Window"
WANDER = 19              # points, 3 mm on a phone: a finger that moves less than this is a tap. Qt's 10 are 1.7 mm

# KDE's own parts (Cut, Copy, Paste over a text field) ask for their translator, which only a C++ program can hand over: they stay English.
# How many words of each one's arguments come before the text
TRANSLATORS = {"i18n": 0, "i18nc": 1, "i18nd": 1, "i18ndc": 2}
ENGLISH = "(function(before) { return (...a) => a[before].replace(/%(\\d)/g, (all, n) => a[before + Number(n)] ?? all) })"


def program():
    """The Qt program itself: QApplication, not QGuiApplication, because KDE's desktop style draws with its widgets."""
    app = QApplication(sys.argv[:1])
    app.setApplicationName("doorman-window")
    app.setApplicationDisplayName("Doorman")
    app.setDesktopFileName("app.doorman")                    # KWin knows the window by this name (packaging/two-panels)
    app.setWindowIcon(QIcon.fromTheme("app.doorman"))
    app.setStartDragDistance(WANDER)
    # Inter is nearest to the iPhone's letters. Emoji by name: with hundreds of fonts Qt's own search ends before that font
    letters = app.font()
    letters.setFamilies([*(["Inter"] if "Inter" in QFontDatabase.families() else []), *letters.families(), "Noto Color Emoji"])
    app.setFont(letters)
    app.setQuitOnLastWindowClosed(False)
    if not os.environ.get("QT_QUICK_CONTROLS_STYLE"):        # the phone's session names its own
        QQuickStyle.setStyle("org.kde.desktop")
        QQuickStyle.setFallbackStyle("Fusion")
    return app


class Window(QObject):
    def __init__(self, messages, conf):
        super().__init__()
        self.backend, self.left, self.insisted = backend.Backend(messages, conf, self), 0, False
        self.state = self.backend.state
        self.engine = QQmlApplicationEngine(self)
        width, height = layout.size(layout.expected())       # known before the pages are made: one or two of them
        self.engine.setInitialProperties({"backend": self.backend, "width": width, "height": height})
        english = self.engine.evaluate(ENGLISH)
        for name, before in TRANSLATORS.items():
            self.engine.globalObject().setProperty(name, english.call([before]))
        self.backend.look()
        self.engine.load(QUrl.fromLocalFile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml", "Main.qml")))
        if not self.engine.rootObjects():
            sys.exit("doorman-window: the window's files could not be loaded")
        self.view = self.engine.rootObjects()[0]
        self.layout = layout.Layout(self.view)
        self.visit = visit.Visit(self.view, self.away, lambda: self.state.calling)
        self.view.leaving.connect(self.away)
        self.view.activeChanged.connect(self._front)
        self.backend.over.connect(self.visit.over)

    @Slot()
    def away(self):
        self.view.rest()
        self.visit.stay()
        self.view.hide()
        self.backend.clock.stop()                            # hidden: nothing to draw, nothing to read

    def come_up(self, token=""):
        """To the front: from the icon, a link or a call. Already in sight, it leaves the cursor where the owner is typing."""
        if not self.view.isVisible():
            self.backend.look()                              # up to date before it shows
            self.layout.as_new()
        if token:                                            # the desktop's yes to come to the front; Qt takes it from here
            os.environ["XDG_ACTIVATION_TOKEN"] = token
        self._show()
        self.backend.clock.start()
        QTimer.singleShot(400, self.insist)

    def _show(self):
        self.view.show()
        self.view.raise_()
        self.view.requestActivate()

    def insist(self):
        """Still behind: some desktops (KWin) bring only a NEW window to the front, unless a tap asked for this one."""
        if self.view.isVisible() and not self.view.isActive() and not self.insisted and not self.layout.tries:
            self.insisted = True                             # once: the screen may be locked
            self.view.hide()
            self._show()
            QTimer.singleShot(2000, lambda: setattr(self, "insisted", False))

    def in_front(self):
        return self.view.isVisible() and self.view.isActive()

    def toggle(self, token=""):
        """A click on the tray icon. In front, or a moment ago: some panels take the focus with the click."""
        if self.view.isVisible() and (self.view.isActive() or time.monotonic() - self.left < .5):
            self.away()
        else:
            self.come_up(token)

    def _front(self):
        self.left = 0 if self.view.isActive() else time.monotonic()

    def asked(self, words, token=""):
        """What a start of the program wants: to come up, for a call or a link, or only to be ready."""
        if "background:1" in words:
            return
        was_open = self.view.isVisible()
        self.come_up(token)
        if "call:now" in words:                              # Doorman opens it, nobody asked
            self.visit.begin(was_open)
        else:
            self.visit.stay()
        self.links(words)

    def links(self, words):
        """tel:, sms: and --dial, from other programs. A link only fills the number in; --dial is the owner's own."""
        for kind, number in filter(None, map(state.link, words)):
            if kind == "settings":
                self.view.openSettings()
            elif number:
                self.view.open(number)
                if kind == "dial":
                    self.backend.phone.when_ready(self.backend.dial)
            elif kind == "keypad":                           # a number is typed in the search box
                self.view.find()
            else:                                            # contacts: the same list, by name
                self.view.toList()
                self.backend.sort("name" if kind == "contacts" else "recent")
        if "contact:1" in words:
            self.view.openContact()


def picture(app, window, path):
    """Tests: the window as it is after the splash."""
    def save():
        window.view.grabWindow().save(path)
        app.quit()
    QTimer.singleShot(2600, save)


def run(messages, conf, words, screenshot=None):
    app = program()
    token = os.environ.pop("XDG_ACTIVATION_TOKEN", "") or os.environ.pop("DESKTOP_STARTUP_ID", "")
    if "background:1" in words:
        single.stand_by(app, APP)
    elif single.other(APP, words, token):
        return 0
    window = Window(messages, conf)
    alone = single.Single(APP, window.asked, app.quit)
    if not alone.alone:                                      # another one was quicker
        single.ask(APP, "ask", " ".join(words), token)
        os._exit(0)
    tray = None if screenshot else trayicon.start(app, window, messages, conf)
    window.asked(words, token)
    if screenshot:
        picture(app, window, screenshot)
    done = app.exec()
    del tray
    sys.stdout.flush()
    os._exit(done)                                       # nothing is left to write, and Qt's taking apart of the pages only makes noise
