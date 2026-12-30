"""Doorman in the tray: gray, or green while there is a call or a message you have not seen. It lives with the window's program, which
runs hidden after the window is closed. Quit ends that one; Doorman itself goes on taking calls."""
import os, subprocess
from gi.repository import Gio, GLib
from . import history
from .tray import Tray

ICONS = "app.doorman-tray", "app.doorman-tray-new"
FORMAT = "%Y-%m-%d %H:%M:%S"


def newest(messages):
    """When somebody last called or wrote. Calls you made or took yourself are nothing new."""
    for e in reversed(history.past(messages)):
        if (any(who == "them" for who, _text in e["items"]) if e["kind"] == "text" else not e["outcome"].startswith("you ")):
            return e["when"].strftime(FORMAT)
    return ""


def start(app, window, messages, conf):
    """Without a session bus there is no tray."""
    try:
        return TrayIcon(Gio.bus_get_sync(Gio.BusType.SESSION), app, window, messages, conf)
    except GLib.Error:
        return None


class TrayIcon:
    """window: come_up(token), toggle(token), in_front(), and its state and visit."""
    def __init__(self, bus, app, window, messages, conf):
        self.app, self.window, self.messages = app, window, messages
        self.file = os.path.join(os.path.dirname(conf), "seen")          # the time of the newest one you have seen
        self.stamp, self.newest = None, ""
        self.tray = Tray(bus, "doorman", "Doorman", ICONS, [("Open Doorman", self.open), ("Quit", self.quit)], click=self.click)
        self.look()
        if not os.path.exists(self.file):                                # the first time: all that is old news
            self.write()
        self.tray.show()
        GLib.timeout_add(1000, self.look)

    def seen(self):
        try:
            with open(self.file, encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            return ""

    def write(self):
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        with open(self.file, "w", encoding="utf-8") as f:
            f.write(self.newest + "\n")

    def look(self):
        stamp = self.window.state.stamp()
        if stamp != self.stamp:
            self.stamp, self.newest = stamp, newest(self.messages)
        new = self.newest > self.seen()
        if new and self.window.in_front() and not self.window.visit.on:    # a call's own window: seen by nobody
            self.write()
            new = False
        self.tray.set(new or any(c["stage"] != "ringing" for c in history.now()) and not self.window.in_front())
        return True

    def click(self, token):
        """Opens it; in front already, closes it. Behind another window it comes to the front."""
        self.window.toggle(token or "")

    def open(self, token):
        self.window.visit.stay()
        self.window.come_up(token or "")

    def quit(self, _token):
        self.tray.hide()
        try:                                                             # else systemd would start it again
            subprocess.Popen(["systemctl", "--user", "stop", "doorman-window.service"], stderr=subprocess.DEVNULL)
        except OSError:
            pass
        GLib.timeout_add(1500, self.app.quit)
