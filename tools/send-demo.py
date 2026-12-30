#!/usr/bin/env python3
"""Pictures of sending a text and of messages in a row, made-up people with 555 numbers: send-demo.py FOLDER (needs a display: xvfb-run)."""
import importlib.machinery, importlib.util, json, os, sys, tempfile, time
from datetime import datetime, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("window", os.path.join(HERE, "..", "doorman-window"))
window = importlib.util.module_from_spec(importlib.util.spec_from_loader("window", loader))
loader.exec_module(window)
from gi.repository import Adw, GdkPixbuf, GLib, Gtk  # noqa: E402

out, home, modem = os.path.abspath(sys.argv[1]), tempfile.mkdtemp(), []
window.outbox.texts.send = lambda number, text, done: modem.append(done)
window.state.STATUS = window.history.STATUS = os.path.join(home, "none.json")
picture = os.path.join(home, "sunset.png")
sky = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 640, 400)
sky.fill(0xe08a4aff)
sky.savev(picture, "png", [], [])
with open(os.path.join(home, "doorman.conf"), "w") as f:
    f.write(f"[doorman]\nmessages = {home}\n")
with open(os.path.join(home, "contacts.json"), "w") as f:
    json.dump({"(555) 555-0123": {"name": "Sam Rivers", "email": "sam@example.com", "address": "12 Harbor Street, Sampletown"}}, f)
TALK = (("in", "Hey"), ("in", "Are we still on for the boat this afternoon? The wind should be down by three and I can bring the cooler"),
        ("in", "file://" + picture), ("in", "Look at that"), ("out", "Nice!"), ("out", "Yes, three works"), ("in", "Great"))
with open(os.path.join(home, "texts.log"), "w") as f:
    for i, (way, text) in enumerate(TALK):
        f.write(f"{datetime.now() - timedelta(minutes=9 - i):%Y-%m-%d %H:%M:%S}\t{way}\t+15555550123\t{text}\n")


def wait(seconds):
    until = time.time() + seconds
    while time.time() < until:
        GLib.MainContext.default().iteration(False)
        time.sleep(.001)


def draw(app):
    win = window.Window(app, home, os.path.join(home, "doorman.conf"))
    win.present()
    wait(2.5)
    win.set_default_size(508, 714)
    wait(.5)
    win.open("(555) 555-0123")
    header = win.strip.name.get_ancestor(Adw.HeaderBar)
    for side in "start", "end":
        getattr(header, f"set_show_{side}_title_buttons")(False)
    Gtk.Settings.get_default().set_property("gtk-enable-animations", True)
    for look in "light", "dark":
        def shot(name, look=look):
            window.splash.save_png(win, os.path.join(out, f"{look}-{name}.png"))
        Adw.StyleManager.get_default().set_color_scheme(getattr(Adw.ColorScheme, "FORCE_" + look.upper()))
        wait(.5)
        win.entry.grab_focus()
        win.entry.set_text("I'll be at the dock")
        wait(.6)
        shot("1-typed")
        win.send()
        for frame in range(12):                                  # the movement
            wait(.02)
            shot(f"2-slide-{frame:02d}")
        wait(.8)
        shot("3-there")
        modem[-1](None)
        wait(.8)
        shot("4-sent")
        win.entry.set_text("Bring sunscreen")
        win.send()
        wait(.5)
        modem[-1]("No signal")
        wait(.8)
        shot("5-failed")
        win.outbox.items.clear()
        win.outbox_changed()
    os._exit(0)


app = Adw.Application(application_id="app.doorman.Demo")
app.connect("activate", draw)
app.run([])
