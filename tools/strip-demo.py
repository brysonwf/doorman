#!/usr/bin/env python3
"""Pictures of the strip over a conversation, made-up people with 555 numbers: strip-demo.py FOLDER (needs a display: xvfb-run)."""
import importlib.machinery, importlib.util, json, os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("window", os.path.join(HERE, "..", "doorman-window"))
window = importlib.util.module_from_spec(importlib.util.spec_from_loader("window", loader))
loader.exec_module(window)
from gi.repository import Adw, GLib  # noqa: E402

FULL, BARE, LONG, NAMED = "(555) 555-0123", "(555) 555-0177", "(555) 555-0142", "(555) 555-0160"
PEOPLE = {FULL: {"name": "Sam Rivers", "email": "sam@example.com", "address": "12 Harbor Street, Sampletown"}, BARE: {"auto": True},
          LONG: {"name": "Alexandria Montgomery-Featherstonehaugh, Harbor Office", "email": "alexandria.montgomery.harbor.office@example.com",
                 "address": "Building 4, 12345 Old Lighthouse Boulevard North, Suite 200, Sampletown, NC 28000"}, NAMED: {"name": "Dentist"}}
out, home = os.path.abspath(sys.argv[1]), tempfile.mkdtemp()
window.state.STATUS = window.history.STATUS = os.path.join(home, "none.json")
with open(os.path.join(home, "doorman.conf"), "w") as f:
    f.write(f"[doorman]\nmessages = {home}\n")
with open(os.path.join(home, "contacts.json"), "w") as f:
    json.dump(PEOPLE, f)
with open(os.path.join(home, "texts.log"), "w") as f:
    for i, number in enumerate((NAMED, LONG, BARE, FULL)):
        plain = "+1" + "".join(c for c in number if c.isdigit())
        f.write(f"2026-12-17 08:{i}0:00\tin\t{plain}\tRunning 10 min late, sorry!\n2026-12-17 08:{i}1:00\tout\t{plain}\tNo problem, see you soon\n")


def wait(seconds):
    until = time.time() + seconds
    while time.time() < until:
        GLib.MainContext.default().iteration(False)
        time.sleep(.002)


def draw(app):
    win = window.Window(app, home, os.path.join(home, "doorman.conf"))
    win.present()
    wait(3)
    header = win.strip.name.get_ancestor(Adw.HeaderBar)
    for look in "light", "dark":
        Adw.StyleManager.get_default().set_color_scheme(getattr(Adw.ColorScheme, "FORCE_" + look.upper()))
        for wide, high in ((1016, 714), (508, 714), (360, 640)):
            win.set_default_size(wide, high)
            for side in "start", "end":                         # a phone's own screen: no window buttons
                getattr(header, f"set_show_{side}_title_buttons")(wide > 508)
            for name, number in (("full", FULL), ("bare", BARE), ("long", LONG), ("named", NAMED)):
                win.open(number)
                wait(.6)
                print(name, look, "asked", wide, "is", win.get_width(), flush=True)
                window.splash.save_png(win, os.path.join(out, f"{name}-{look}-{wide}.png"))
        if look == "light":                                     # they are on the phone
            win.state.callers = [FULL]
            win.open(FULL)
            wait(.6)
            window.splash.save_png(win, os.path.join(out, "call-light-360.png"))
            win.state.callers = []
    os._exit(0)


app = Adw.Application(application_id="app.doorman.Demo")
app.connect("activate", draw)
app.run([])
