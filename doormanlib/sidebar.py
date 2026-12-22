"""The left side of Doorman's window: a search field, the conversations (newest first), and the contacts under them."""
from gi.repository import Adw, Gtk, Pango
from . import contacts, history


def line(text, *classes, **more):
    return Gtk.Label(label=text, xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=list(classes), **more)


class Sidebar(Gtk.Box):
    def __init__(self, people, opened):
        """opened(number): the owner chose this conversation."""
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.people, self.opened, self.last = people, opened, ([], None)
        self.search = Gtk.SearchEntry(placeholder_text="Search", margin_start=12, margin_end=12, margin_top=4,
                                      margin_bottom=8)
        self.search.connect("search-changed", lambda _e: self.fill(*self.last))
        self.append(self.search)
        self.talks, self.book = self._list(), self._list()
        self.append(Gtk.ScrolledWindow(child=self.talks, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.append(Gtk.Separator())
        self.shown = Gtk.Revealer(child=Gtk.ScrolledWindow(child=self.book, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                                           propagate_natural_height=True, max_content_height=260))
        content = Adw.ButtonContent(icon_name="avatar-default-symbolic", label="Contacts", halign=Gtk.Align.START)
        button = Gtk.ToggleButton(child=content, css_classes=["flat"], margin_start=6, margin_end=6, margin_top=4,
                                  margin_bottom=4)
        button.bind_property("active", self.shown, "reveal-child", 0)
        self.append(self.shown)
        self.append(button)

    def _list(self):
        box = Gtk.ListBox(css_classes=["navigation-sidebar", "threads"])
        box.connect("row-activated", lambda _b, row: self.opened(row.number))
        return box

    def _row(self, number, second, side=None):
        name = self.people.name(number)
        picture = Adw.Avatar(size=44, text=name, show_initials=name != number, valign=Gtk.Align.CENTER)
        top = Gtk.Box(spacing=6)
        top.append(line(name, "heading", hexpand=True))
        if side:
            top.append(Gtk.Label(label=side, css_classes=["when"]))
        under = Gtk.Label(label=second, xalign=0, yalign=0, wrap=True, lines=2, ellipsize=Pango.EllipsizeMode.END,
                          wrap_mode=Pango.WrapMode.WORD_CHAR, css_classes=["preview"])
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, valign=Gtk.Align.CENTER, hexpand=True)
        words.append(top)
        words.append(under)
        box = Gtk.Box(spacing=10, margin_top=7, margin_bottom=7)
        box.append(picture)
        box.append(words)
        row = Gtk.ListBoxRow(child=box)
        row.number = number
        return row

    def fill(self, talks, chosen):
        self.last = (talks, chosen)
        wanted = self.search.get_text().strip().lower()
        self.talks.remove_all()
        self.book.remove_all()
        for number, entries in talks:
            said = " ".join(text for e in entries for _side, text in e["items"])
            if wanted and wanted not in f"{self.people.name(number)} {number} {said}".lower():
                continue
            when = entries[-1]["when"]
            day = history.day_label(when)
            row = self._row(number, contacts.last_line(entries[-1]), history.clock(when) if day == "Today" else day)
            self.talks.append(row)
            if number == chosen:
                self.talks.select_row(row)
        for number in self.people.listed():
            if number != self.people.me and (not wanted or wanted in f"{self.people.name(number)} {number}".lower()):
                self.book.append(self._row(number, "Blocked" if self.people.blocked(number) else
                                           number if self.people.named(number) else "Added automatically"))
