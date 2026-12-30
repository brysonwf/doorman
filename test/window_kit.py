"""Hands and eyes for tests of the real window: on Qt's "offscreen" with a pretended screen, a pretended modem and made-up people."""
import json, os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "tools")]
SCREENS = {"phone": ("DSI-1", 508, 714), "monitor": ("DP-1", 1920, 1080)}


def screen(kind):
    """What a program needs in its environment to run on that screen."""
    name, width, height = SCREENS[kind]
    path = os.path.join(tempfile.mkdtemp(), "screens.json")
    with open(path, "w") as f:
        json.dump({"screens": [{"name": name, "x": 0, "y": 0, "width": width, "height": height, "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}, f)
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS")}
    return env | {"QT_QPA_PLATFORM": "offscreen:configfile=" + path, "QT_QUICK_BACKEND": "software", "XDG_RUNTIME_DIR": tempfile.mkdtemp(),
                  "QT_QUICK_CONTROLS_STYLE": "org.kde.breeze", "QT_QUICK_CONTROLS_MOBILE": str(kind == "phone").lower()}


class Hand:
    """One window and what a finger does in it."""
    def __init__(self, home):
        from PySide6 import QtCore, QtGui
        import sample
        from doormanlib import history, options, state, window
        self.qt, self.gui = QtCore, QtGui
        history.now.__defaults__ = (os.path.join(home, "none.json"),)
        self.status = state.STATUS = history.now.__defaults__[0]
        state.TAKE = os.path.join(home, "take")
        options.switch = lambda _what: "off"
        self.app = window.program()
        self.win = window.Window(home, os.path.join(home, "doorman.conf"))
        self.view, self.backend = self.win.view, self.win.backend
        self.modem = sample.Modem(self.backend.phone, self.backend.look)

    def wait(self, seconds=.8):
        """Runs the window; returns the longest time in ms that it did not answer."""
        until, longest = time.monotonic() + seconds, 0
        while time.monotonic() < until:
            start = time.perf_counter()
            self.app.processEvents()
            self.qt.QCoreApplication.sendPostedEvents(None, self.qt.QEvent.Type.DeferredDelete.value)
            longest = max(longest, time.perf_counter() - start)
            time.sleep(.001)
        return longest * 1000

    def under(self, kind="QQuickItem", item=None):
        item = item or self.view.contentItem()
        found = [item] if item.inherits(kind) else []
        for child in item.childItems():
            if child.isVisible() and child.opacity() > 0:
                found += self.under(kind, child)
        return found

    def there(self, item):
        """Its place in the window: x, y of its middle."""
        at = item.mapToScene(self.qt.QPointF(item.width() / 2, item.height() / 2))
        return at.x(), at.y()

    def in_sight(self, item):
        x, y = self.there(item)
        return 0 <= x < self.view.width() and 0 <= y < self.view.height()

    def get(self, words, kind="QQuickAbstractButton"):
        """The button (or whatever kind) with these words, in sight."""
        for item in self.under(kind):
            if item.property("text") == words and self.in_sight(item):
                return item
        raise LookupError(f"no {words!r} in sight; there is {[i.property('text') for i in self.under(kind) if self.in_sight(i)]}")

    def field(self, name):
        return next(i for i in self.under("QQuickTextInput") if i.objectName() == name)

    def texts(self):
        return [t.property("text") for t in self.under("QQuickText") if t.property("text") and self.in_sight(t)]

    def mouse(self, what, x, y):
        kinds, button = self.qt.QEvent.Type, self.qt.Qt.MouseButton
        kind, down = (kinds.MouseButtonPress, button.LeftButton) if what == "press" else (kinds.MouseButtonRelease, button.NoButton)
        at = self.qt.QPointF(x, y)
        self.qt.QCoreApplication.sendEvent(self.view, self.gui.QMouseEvent(kind, at, at, at, button.LeftButton, down,
                                                                          self.qt.Qt.KeyboardModifier.NoModifier))

    def tap(self, what, kind="QQuickAbstractButton", after=.6):
        self.press(*self.there(self.get(what, kind) if isinstance(what, str) else what), after)

    def press(self, x, y, after=.6):
        self.mouse("press", x, y)
        self.wait(.05)
        self.mouse("release", x, y)
        self.wait(after)

    def key(self, key, words=""):
        for kind in self.qt.QEvent.Type.KeyPress, self.qt.QEvent.Type.KeyRelease:
            self.qt.QCoreApplication.sendEvent(self.view, self.gui.QKeyEvent(kind, key, self.qt.Qt.KeyboardModifier.NoModifier, words))
        self.wait(.1)

    def write(self, words):
        for ch in words:
            self.key(0, ch)

    def underlined(self, word):
        """What a phone's keyboard does with a word it has not handed over yet."""
        self.qt.QCoreApplication.sendEvent(self.view.activeFocusItem(), self.gui.QInputMethodEvent(word, []))
        self.wait(.1)

    def enter(self):
        self.key(self.qt.Qt.Key.Key_Return)

    def chat(self):
        """The conversation as it is shown, the newest last: (kind, words)."""
        return [(line["kind"], line["words"]) for line in reversed(self.backend.cells.lines)]

    def names(self):
        return [line["name"] for line in self.backend.rows.lines]


def finish(use, hand):
    try:
        use(hand)
        print("all good", flush=True)
        code = 0
    except BaseException:
        import traceback
        traceback.print_exc()
        code = 1
    os._exit(code)
