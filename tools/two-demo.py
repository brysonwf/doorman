#!/usr/bin/env python3
"""Doorman's window with made-up people and 555 numbers, for a look at how a desktop places it. It stays open: two-demo.py"""
import importlib.machinery, importlib.util, json, os, tempfile
from datetime import datetime, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("window", os.path.join(HERE, "..", "doorman-window"))
window = importlib.util.module_from_spec(importlib.util.spec_from_loader("window", loader))
loader.exec_module(window)
from gi.repository import Adw, GLib  # noqa: E402

PEOPLE = {"(555) 555-0123": {"name": "Sam Rivers", "email": "sam@example.com", "address": "12 Harbor Street, Sampletown"},
          "(555) 555-0142": {"name": "Alex Harbor"}, "(555) 555-0160": {"name": "Dentist"}, "(555) 555-0177": {"auto": True}}
TALK = (("in", "0177", "Your package is at the front desk"), ("in", "0160", "See you Thursday at 10"), ("out", "0160", "Thanks, I'll be there"),
        ("in", "0142", "Did you see the game?"), ("in", "0123", "Hey"), ("in", "0123", "Are we still on for the boat this afternoon?"),
        ("in", "0123", "The wind should be down by three and I can bring the cooler"), ("out", "0123", "Nice!"),
        ("out", "0123", "Yes, three works"), ("in", "0123", "Great, see you at the dock"))
home = tempfile.mkdtemp()
window.outbox.texts.send = lambda number, text, done: GLib.timeout_add(800, lambda: done(None))
window.state.STATUS = window.history.STATUS = os.path.join(home, "none.json")
with open(os.path.join(home, "doorman.conf"), "w") as f:
    f.write(f"[doorman]\nmessages = {home}\n")
with open(os.path.join(home, "contacts.json"), "w") as f:
    json.dump(PEOPLE, f)
with open(os.path.join(home, "texts.log"), "w") as f:
    for i, (way, number, text) in enumerate(TALK):
        f.write(f"{datetime.now() - timedelta(minutes=12 - i):%Y-%m-%d %H:%M:%S}\t{way}\t+1555555{number}\t{text}\n")


def start(app):
    win = window.Window(app, home, os.path.join(home, "doorman.conf"))
    win.present()


app = Adw.Application(application_id="app.doorman")
app.connect("activate", start)
app.run([])
