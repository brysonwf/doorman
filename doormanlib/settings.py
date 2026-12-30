"""Doorman's settings: the gear in its window, and "Doorman" in the desktop's control center (doorman-window --settings)."""
from gi.repository import Adw, GLib, Gtk
from .options import NUMBERS, Options


def page(path):
    options = Options(path, GLib.timeout_add, GLib.source_remove)
    out = Adw.PreferencesPage(title="Doorman", icon_name="call-start-symbolic")

    calls = Adw.PreferencesGroup(title="Call screening")
    screen = Adw.SwitchRow(title="Screen calls",
                           subtitle="Doorman answers at once and turns the call into a text, while your phone rings. Off: calls just ring")
    screen.set_active(options.screening)
    screen.connect("notify::active", lambda r, _p: options.screen(r.get_active()))
    calls.add(screen)
    for key, title, low, high, step in NUMBERS:
        row = Adw.SpinRow.new_with_range(low, high, step)
        row.set_title(title)
        row.set_value(options.numbers[key])
        row.connect("notify::value", lambda r, _p, k=key: options.number(k, r.get_value()))
        calls.add(row)
    out.add(calls)

    notes = Adw.PreferencesGroup(title="Notifications")
    row = Adw.SwitchRow(title="Show notifications", subtitle="A call, a new message, its words as they come")
    row.set_active(options.notes)
    row.connect("notify::active", lambda r, _p: options.notify(r.get_active()))
    notes.add(row)
    out.add(notes)
    book = Adw.PreferencesGroup(title="Contacts")
    cards = Adw.ActionRow(title="Import contacts", subtitle="A .vcf file, as Google Contacts, iPhone and Android export it",
                          activatable=True)

    def chosen(dialog, result):
        try:
            cards.set_subtitle(options.take_cards(dialog.open_finish(result).get_path()))
        except GLib.Error:                                       # closed without choosing
            pass
    cards.connect("activated", lambda r: Gtk.FileDialog(title="Contacts file").open(r.get_root(), None, chosen))
    book.add(cards)
    out.add(book)
    return out
