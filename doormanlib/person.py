# SPDX-License-Identifier: GPL-2.0-or-later
"""One contact, as a page of the window: the picture and the name, call, message, the fields to fill in, block.
What is typed is kept when the page is left: there is nothing to confirm."""
from gi.repository import Adw, Gtk
from .fingers import once

FIELDS = (("name", "Name"), ("email", "Email"), ("address", "Address"), ("notes", "Notes"))


class Person(Adw.PreferencesPage):
    def __init__(self, people, number, call, write):
        """call and write: what the two buttons do (no number needed)."""
        super().__init__()
        self.people, self.number = people, number
        entry = people.entry(number)
        self.face = Adw.Avatar(size=96)
        self.title = Gtk.Label(css_classes=["title-1"], wrap=True, justify=Gtk.Justification.CENTER)
        buttons = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=6)
        for icon, words, clicked in (("call-start-symbolic", "Call", call), ("mail-message-new-symbolic", "Message", write)):
            button = Gtk.Button(child=Adw.ButtonContent(icon_name=icon, label=words), css_classes=["pill"])
            button.connect("clicked", once(lambda _b, act=clicked: act()))
            buttons.append(button)
        top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for child in (self.face, self.title, buttons):
            top.append(child)
        head = Adw.PreferencesGroup()
        head.add(top)
        self.add(head)

        fields = Adw.PreferencesGroup()
        self.rows = {}
        for key, title in FIELDS:
            row = self.rows[key] = Adw.EntryRow(title=title, text=entry.get(key, ""))
            fields.add(row)
            if key == "name":
                row.connect("changed", lambda *_: self.show_name())
                fields.add(Adw.ActionRow(title="Phone", subtitle=number, subtitle_selectable=True, css_classes=["property"]))
        self.add(fields)

        more = Adw.PreferencesGroup()
        block = Adw.SwitchRow(title="Block", subtitle="Calls are turned away, texts stay quiet", active=people.blocked(number))
        block.connect("notify::active", lambda r, _p: people.block(number, r.get_active()))
        more.add(block)
        self.add(more)
        self.show_name()

    def show_name(self):
        name = self.rows["name"].get_text().strip()
        self.face.set_text(name or self.number)
        self.face.set_show_initials(bool(name))
        self.title.set_text(name or self.people.name(self.number, given=False))

    def save(self):
        self.people.edit(self.number, {key: row.get_text() for key, row in self.rows.items()})
