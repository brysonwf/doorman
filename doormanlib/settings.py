"""Doorman's settings: the gear in its window, and "Doorman" in the desktop's control center (doorman-window --settings)."""
import os, subprocess
from gi.repository import Adw, GLib, Gtk
from .config import load_config, write
from . import contacts, history


def switch(what):
    """doorman-switch on|off|status (call screening); "off" when it is not installed (tests)."""
    try:
        return subprocess.run(["doorman-switch", what], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return "off"


def page(path):
    cfg = load_config(path)
    out = Adw.PreferencesPage(title="Doorman", icon_name="call-start-symbolic")

    def changed(key, value):
        write(path, key, value)
        if not history.now():                                    # it reads these at the start; never amid a call
            subprocess.Popen(["systemctl", "--user", "try-restart", "doorman.service"])

    calls = Adw.PreferencesGroup(title="Call screening")
    screen = Adw.SwitchRow(title="Screen calls",
                           subtitle="Doorman answers first; the caller presses 1 to ring you. Off: calls just ring")
    screen.set_active(switch("status") == "on")
    screen.connect("notify::active", lambda r, _p: switch("on" if r.get_active() else "off"))
    calls.add(screen)
    for key, title, low, high in (("answer_seconds", "Answer after (seconds)", 0, 30),
                                  ("ring_seconds", "Ring you for (seconds)", 5, 60),
                                  ("max_message_seconds", "Longest message (seconds)", 15, 600)):
        row = Adw.SpinRow.new_with_range(low, high, 5 if high > 60 else 1)
        row.set_title(title)
        row.set_value(cfg.getfloat(key))
        row.connect("notify::value", lambda r, _p, k=key: changed(k, int(r.get_value())))
        calls.add(row)
    out.add(calls)

    notes = Adw.PreferencesGroup(title="Notifications")
    row = Adw.SwitchRow(title="Show notifications", subtitle="Someone pressed 1, a new message, its words as they come")
    row.set_active(bool(cfg["notify"].strip()))

    def notify(r, _p):
        for key in ("notify", "live_notify"):
            changed(key, None if r.get_active() else "")
    row.connect("notify::active", notify)
    notes.add(row)
    out.add(notes)
    book = Adw.PreferencesGroup(title="Contacts")
    cards = Adw.ActionRow(title="Import contacts", subtitle="A .vcf file, as Google Contacts, iPhone and Android export it",
                          activatable=True)

    def chosen(dialog, result):
        try:
            with open(dialog.open_finish(result).get_path(), encoding="utf-8", errors="replace") as f:
                count = contacts.Contacts(os.path.join(os.path.dirname(path), "contacts.json")).add_cards(f.read())
            cards.set_subtitle(f"{count} numbers added")
        except (GLib.Error, OSError) as e:
            cards.set_subtitle(f"Not imported: {e}")
    cards.connect("activated", lambda r: Gtk.FileDialog(title="Contacts file").open(r.get_root(), None, chosen))
    book.add(cards)
    out.add(book)
    return out


def dialog(parent, path):
    box = Adw.PreferencesDialog(title="Settings")
    box.add(page(path))
    box.present(parent)


def window(app, path):
    win = Adw.PreferencesWindow(application=app, title="Doorman Settings", default_width=520, default_height=560,
                                search_enabled=False)
    win.add(page(path))
    win.present()
    return win


