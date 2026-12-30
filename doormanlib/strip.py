"""The strip over a conversation: who it is. The name (it opens their contact page) and their number, which is the call button; under
them the email and the address, if there are any. No picture: the list has it (2026-12-29)."""
from gi.repository import Adw, Gtk, Pango
from . import contacts
from .fingers import once


def line(*classes, **more):
    return Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=list(classes), **more)


class Strip:
    def __init__(self, view, contact, call):
        """view: the conversation, with its header. contact(button) and call(): what the name and the number do."""
        self.who = line("who")
        self.name = Gtk.Button(child=self.who, css_classes=["flat", "name"], valign=Gtk.Align.CENTER)
        self.name.connect("clicked", contact)
        view.header.pack_start(self.name)
        self.number = Adw.ButtonContent(icon_name="call-start-symbolic", valign=Gtk.Align.CENTER)
        self.call = Gtk.Button(child=self.number, css_classes=["number"], valign=Gtk.Align.CENTER)
        self.call.connect("clicked", once(lambda _b: call()))
        view.header.pack_end(self.call)
        # Too long for one line together: the longer one gets the dots
        self.email, self.address = line("part"), line("part")
        row = Gtk.Box(spacing=14)
        row.append(self.email)
        row.append(self.address)
        row.set_css_classes(["more"])                                          # shortened: the contact page has all of it
        self.more = row                                                        # only to read: the name above it opens that page
        view.add_top_bar(self.more)

    def show(self, number, people, busy):
        """busy: they are on the phone now, so there is nobody to call."""
        who = contacts.head(people, number)
        self.who.set_text(who["name"])
        (self.who.remove_css_class if who["known"] else self.who.add_css_class)("dim-label")
        self.name.set_sensitive(who["real"])
        self.name.set_tooltip_text(f"{people.name(number)}: open this contact" if who["real"] else None)
        self.call.set_visible(who["real"])
        self.call.set_sensitive(not busy)
        self.number.set_label(who["number"])
        self.call.set_tooltip_text(f"Call {number}")
        self.call.update_property([Gtk.AccessibleProperty.LABEL], [f"Call {number}"])
        for label, words in ((self.email, who["email"]), (self.address, who["address"])):
            label.set_text(words)
            label.set_visible(bool(words))
        self.more.set_visible(bool(who["email"] or who["address"]))
        self.more.set_tooltip_text("\n".join(filter(None, (who["email"], who["address"]))) or None)
