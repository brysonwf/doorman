"""The left side of Doorman's window: conversations on top, contacts at the bottom."""
from gi.repository import Adw, Gtk, Pango
from . import contacts, history


def line(text, *classes, **more):
    return Gtk.Label(label=text, xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=list(classes), **more)


class Sidebar(Gtk.Box):
    def __init__(self, people, opened):
        """opened(number): the owner chose this conversation."""
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.people, self.opened, self.filling = people, opened, False
        self.talks, self.book = self._list(), self._list()
        self.append(Gtk.ScrolledWindow(child=self.talks, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.append(Gtk.Separator())
        self.shown = Gtk.Revealer(child=Gtk.ScrolledWindow(child=self.book, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                                           propagate_natural_height=True, max_content_height=260))
        content = Adw.ButtonContent(icon_name="avatar-default-symbolic", label="Contacts", halign=Gtk.Align.START)
        button = Gtk.ToggleButton(child=content, css_classes=["flat"], margin_start=6, margin_end=6, margin_top=4, margin_bottom=4)
        button.bind_property("active", self.shown, "reveal-child", 0)
        self.append(self.shown)
        self.append(button)

    def _list(self):
        box = Gtk.ListBox(css_classes=["navigation-sidebar"])
        box.connect("row-activated", lambda _b, row: self.opened(row.number))
        return box

    def _row(self, number, second, side=None):
        named = self.people.named(number)
        picture = Adw.Avatar(size=36, text=self.people.name(number), show_initials=named)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, hexpand=True)
        words.append(line(self.people.name(number), *(["heading"] if named else [])))
        words.append(line(second, "caption", "dim-label"))
        box = Gtk.Box(spacing=10, margin_top=6, margin_bottom=6)
        for child in (picture, words):
            box.append(child)
        if side:
            box.append(Gtk.Label(label=side, valign=Gtk.Align.START, css_classes=["caption", "dim-label"]))
        row = Gtk.ListBoxRow(child=box)
        row.number = number
        return row

    def fill(self, talks, chosen):
        self.talks.remove_all()
        self.book.remove_all()
        for number, entries in talks:
            when = entries[-1]["when"]
            day = history.day_label(when)
            row = self._row(number, contacts.last_line(entries[-1]), history.clock(when) if day == "Today" else day)
            self.talks.append(row)
            if number == chosen:
                self.talks.select_row(row)
        for number in self.people.listed():
            self.book.append(self._row(number, number if self.people.named(number) else "Added automatically"))
