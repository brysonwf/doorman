# SPDX-License-Identifier: GPL-2.0-or-later
"""One window program at a time, reached the standard way (org.freedesktop.Application on the session bus): a second start hands its words
to the first one, which comes to the front. A window left open on another screen (a monitor with a desktop of its own) closes, and the new
one takes over."""
import os, sys, time
from PySide6.QtCore import ClassInfo, QObject, Slot
from PySide6.QtDBus import QDBusConnection, QDBusMessage, QDBusServiceWatcher

INTERFACE = "org.freedesktop.Application"
NOTE = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "doorman-window-screen")


def path(name):
    return "/" + name.replace(".", "/")


def screen():
    """The one this program would open on."""
    return os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY") or ""


def runs(name):
    bus = QDBusConnection.sessionBus()
    return bus.isConnected() and bool(bus.interface().isServiceRegistered(name).value())


def ask(name, action, words, token=""):
    """An action of the one that runs. True if it answered."""
    message = QDBusMessage.createMethodCall(name, path(name), INTERFACE, "ActivateAction")
    message.setArguments([action, [words], {"activation-token": token} if token else {}])
    return QDBusConnection.sessionBus().call(message).type() == QDBusMessage.MessageType.ReplyMessage


def elsewhere():
    try:
        with open(NOTE, encoding="utf-8") as f:
            return f.read() != screen()
    except OSError:
        return False


def other(name, words, token):
    """Another one runs already on this screen: it does what the words say. True if it did. One on another screen is sent away."""
    if not runs(name):
        return False
    if not elsewhere():
        return ask(name, "ask", " ".join(words), token)
    ask(name, "leave", "")
    until = time.monotonic() + 2
    while runs(name) and time.monotonic() < until:
        time.sleep(.05)
    return False


def stand_by(app, name):
    """In the background, behind a window that is open already: wait until it has gone, then be the one that is ready."""
    if not runs(name):
        return
    watch = QDBusServiceWatcher(name, QDBusConnection.sessionBus(), QDBusServiceWatcher.WatchModeFlag.WatchForUnregistration)
    watch.serviceUnregistered.connect(lambda _name: os.execv(sys.executable, [sys.executable, *sys.argv]))
    app.exec()


@ClassInfo({"D-Bus Interface": INTERFACE})
class Single(QObject):
    def __init__(self, name, asked, leave):
        """asked(words, token): what a second start wants; leave(): this one ends."""
        super().__init__()
        self.asked, self.leave = asked, leave
        bus = QDBusConnection.sessionBus()
        bus.registerObject(path(name), self, QDBusConnection.RegisterOption.ExportAllSlots)
        self.alone = bus.registerService(name) or not bus.isConnected()
        if self.alone:
            with open(NOTE, "w", encoding="utf-8") as f:
                f.write(screen())

    @Slot("QVariantMap")
    def Activate(self, about):                               # noqa: N802  the standard's names
        self.asked([], about.get("activation-token", ""))

    @Slot("QStringList", "QVariantMap")
    def Open(self, links, about):                            # noqa: N802
        self.asked(list(links), about.get("activation-token", ""))

    @Slot(str, "QVariantList", "QVariantMap")
    def ActivateAction(self, action, values, about):         # noqa: N802
        if action == "leave":
            self.leave()
        elif action == "ask":
            self.asked(str(values[0]).split() if values else [], about.get("activation-token", ""))
