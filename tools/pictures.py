#!/usr/bin/env python3
"""Pictures of the window with made-up people:  tools/pictures.py OUT [phone|monitor|here] [light|dark]
phone, monitor: on Qt's "offscreen" with a pretended screen, without graphics chip: no letters in the avatars and rough corners.
here: on the screen there is. Needs PySide6 and Kirigami (docker: pretend-duo-kde)."""
import json, os, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..")]
SCREENS = {"phone": ("DSI-1", 508, 714), "monitor": ("DP-1", 1920, 1080)}


def screens(kind):
    """Qt's options for one pretended screen."""
    name, width, height = SCREENS[kind]
    path = os.path.join(tempfile.mkdtemp(), "screens.json")
    with open(path, "w") as f:
        json.dump({"screens": [{"name": name, "x": 0, "y": 0, "width": width, "height": height, "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}, f)
    return "offscreen:configfile=" + path


def main():
    out, kind, look = (sys.argv + ["phone", "light"])[1:4]
    if kind != "here":
        os.environ.update(QT_QPA_PLATFORM=screens(kind), QT_QPA_PLATFORMTHEME="KDE", XDG_CURRENT_DESKTOP="KDE", QT_QUICK_BACKEND="software")
    if kind == "phone":
        os.environ.update(QT_QUICK_CONTROLS_STYLE="org.kde.breeze", QT_QUICK_CONTROLS_MOBILE="true")
    subprocess.run(["plasma-apply-colorscheme", "BreezeDark" if look == "dark" else "BreezeLight"], stdout=subprocess.DEVNULL, check=False)
    subprocess.run(["kwriteconfig6", "--file", "kdeglobals", "--group", "Icons", "--key", "Theme", "breeze-dark" if look == "dark" else "breeze"],
                   check=False)
    import sample
    from doormanlib import history, settingsface, state, window
    home = sample.folder()
    history.STATUS = state.STATUS = os.path.join(home, "none.json")
    history.now.__defaults__ = (history.STATUS,)
    settingsface.Options.screen = lambda *_a: None
    app = window.program()
    win = window.Window(home, f"{home}/doorman.conf")
    modem = sample.Modem(win.backend.phone, win.backend.look)

    def wait(seconds=1.0):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            app.processEvents()
            time.sleep(.005)

    def shot(name):
        wait()
        win.view.grabWindow().save(f"{out}/{look}-{name}.png")
        print(name, flush=True)
    win.asked([])
    wait(2.2)
    shot("list")
    win.view.open(sample.SAM)
    shot("talk")
    win.view.openContact()
    shot("contact")
    win.view.openSettings()
    shot("settings")
    win.view.home()
    modem.call(3)
    shot("rings")
    modem.call(4)
    modem.call(5, sample.DENTIST, "/two")
    shot("call")
    modem.phone.calls.clear()
    sample.live(history.STATUS)
    win.backend.look()
    shot("live")
    os._exit(0)


if __name__ == "__main__":
    main()
