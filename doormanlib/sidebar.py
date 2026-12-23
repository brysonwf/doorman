"""The list side of Doorman's window: Messages, Contacts and Keypad. A narrow window (a phone) has tabs under them, as phone
apps do; a wide one has three buttons at the top instead, and stays a desktop app."""
from gi.repository import Adw, Gtk, Pango
from . import contacts, dialpad, history


def line(text, *classes, **more):
    return Gtk.Label(label=text, xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=list(classes), **more)


class Sidebar(Gtk.Box):
    def __init__(self, people, opened, call, write):
        """opened(number): the owner chose this conversation. call, write: the Keypad's two buttons."""
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.people, self.opened, self.last, self.single = people, opened, ([], None), False
        self.pages = Adw.ViewStack(vexpand=True)
        self.talks, self.book = self._list(), self._list()
        self.search, self.find = self._page("messages", "Messages", "user-available-symbolic", self.talks), \
            self._page("contacts", "Contacts", "avatar-default-symbolic", self.book)
        self.keys = dialpad.Dialpad(people, call, write)
        room = Gtk.ScrolledWindow(child=self.keys, hscrollbar_policy=Gtk.PolicyType.NEVER)       # a low window scrolls
        self.pages.add_titled_with_icon(room, "keypad", "Keypad", "input-dialpad-symbolic")
        self.append(self.pages)
        self.tabs = Adw.ViewSwitcherBar(stack=self.pages)
        self.append(self.tabs)
        self.switch = Gtk.Box(css_classes=["linked"], halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        for page, icon, hint in (("messages", "user-available-symbolic", "Messages"),
                                 ("contacts", "avatar-default-symbolic", "Contacts"),
                                 ("keypad", "input-dialpad-symbolic", "Keypad")):
            self.switch.append(self._button(page, icon, hint))

    def _button(self, page, icon, hint):
        """For a wide window's header: shows this page."""
        def show(_button):
            self.pages.set_visible_child_name(page)
            button.set_active(True)                   # pressed again: it stays on
        button = Gtk.ToggleButton(icon_name=icon, tooltip_text=hint, active=page == "messages", width_request=46)
        button.connect("clicked", show)
        self.pages.connect("notify::visible-child-name", lambda p, _w: button.set_active(p.get_visible_child_name() == page))
        return button

    def _page(self, name, title, icon, rows):
        search = Gtk.SearchEntry(placeholder_text="Search", margin_start=12, margin_end=12, margin_top=4, margin_bottom=8)
        search.connect("search-changed", lambda _e: self.fill(*self.last))
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        page.append(search)
        page.append(Gtk.ScrolledWindow(child=rows, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.pages.add_titled_with_icon(page, name, title, icon)
        return search

    def set_single(self, single):
        """A phone shows the list alone: no conversation is marked as the open one there."""
        self.single = single
        self.tabs.set_reveal(single)
        self.switch.set_visible(not single)
        self.fill(*self.last)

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
        wanted, person = (e.get_text().strip().lower() for e in (self.search, self.find))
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
            if number == chosen and not self.single:
                self.talks.select_row(row)
        for number in self.people.listed():
            if number != self.people.me and person in f"{self.people.name(number)} {number}".lower():
                self.book.append(self._row(number, "Blocked" if self.people.blocked(number) else
                                           number if self.people.named(number) else "Added automatically"))
