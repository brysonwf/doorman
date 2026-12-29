"""The list side of Doorman's window: everybody, by the newest call or text or by name. Whoever calls or texts becomes a contact
by itself, so contacts are only another order of the same list. The search box also takes a new number: Enter makes it a
contact and opens its conversation, to write or to call: no keypad, no New message button."""
import re
from gi.repository import Adw, GLib, Gtk, Pango
from . import contacts, fingers, history, texts

ORDERS = ("recent", "name")


def typed_number(text):
    """The number in the search box as the conversations have it, or None: it is a name, or too short to write to."""
    digits = re.sub(r"\D", "", text)
    return history.pretty(texts.dialable(text)) if len(digits) >= 3 and re.fullmatch(r"[\d\s()+.-]+", text) else None


def line(text, *classes, **more):
    return Gtk.Label(label=text, xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=list(classes), **more)


class Sidebar(Gtk.Box):
    def __init__(self, people, opened, write, order="recent", ordered=lambda order: None):
        """opened(number): the owner chose this conversation. write(number): the same, to write to it at once.
        ordered(order): the owner chose this order."""
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.people, self.opened, self.write, self.last = people, opened, write, []
        self.number, self.callers, self.beside = None, [], False
        self.talks = Gtk.ListBox(css_classes=["navigation-sidebar", "threads"])
        self.talks.connect("row-activated", lambda _b, row: self.choose(row))
        self.search = Gtk.SearchEntry(placeholder_text="Name or number", hexpand=True, css_classes=["find"])
        self.search.connect("search-changed", lambda _e: self.fill(self.last))
        self.search.connect("activate", self.enter)
        self.order = Gtk.DropDown.new_from_strings(["Recent", "Name"])
        self.order.set_tooltip_text("Sort by")
        self.order.add_css_class("orders")
        self.sort(order)
        self.order.connect("notify::selected", lambda *_: (ordered(ORDERS[self.order.get_selected()]), self.fill(self.last)))
        top = Gtk.Box(spacing=8, margin_start=12, margin_end=12, margin_top=4, margin_bottom=8)
        top.append(self.search)
        top.append(self.order)
        self.append(top)
        self.scroll = Gtk.ScrolledWindow(child=self.talks, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.append(self.scroll)
        self.touched, self.drawn = fingers.Touched(self.talks), {}

    def beside_it(self, beside):
        """beside: the conversation stands next to the list, so the list marks whose it is."""
        self.beside = beside
        self.talks.set_selection_mode(Gtk.SelectionMode.SINGLE if beside else Gtk.SelectionMode.NONE)
        self.mark()

    def mark(self, into_sight=False):
        rows = [self.talks.get_row_at_index(i) for i in range(len(list(self.talks)))]
        row = next((r for r in rows if r.number == self.number and not r.new), None)
        if self.beside:
            self.talks.select_row(row)
            if row and into_sight:                       # once it has a height
                GLib.timeout_add(50, lambda: row.get_root() and self.scroll.get_child().scroll_to(row, None) and False)

    def sort(self, order):
        self.order.set_selected(ORDERS.index(order) if order in ORDERS else 0)

    def choose(self, row):
        if row.new:
            self.begin(row.number)
        else:
            self.opened(row.number)

    def begin(self, number):
        self.people.add(number)
        self.search.set_text("")
        self.write(number)

    def enter(self, _entry):
        """Enter in the search box: the number typed there, else the first one found."""
        text = self.search.get_text().strip()
        self.fill(self.last)
        row = self.talks.get_row_at_index(0)
        if text and row:
            self.begin(typed_number(text) or row.number)

    def _row(self, number, second, side=None, new=False):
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
        row.number, row.new = number, new
        return row

    def everyone(self, talks):
        """[(number, its calls and texts)]: the conversations, and the contacts that have none yet, in the chosen order."""
        having = dict(talks)
        rows = [*talks, *((n, []) for n in self.people.listed() if n not in having and n != self.people.me)]
        if ORDERS[self.order.get_selected()] == "name":
            rows.sort(key=lambda r: (self.people.name(r[0]) == r[0], self.people.name(r[0]).lower()))
        else:                                            # who is calling now is the newest
            rows.sort(key=lambda r: r[0] not in self.callers)
        return rows

    def fill(self, talks, number=None, callers=None):
        """number: whose conversation is open. callers: on the phone now. Left out: as before."""
        other = number and number != self.number
        self.last, self.number, self.callers = talks, number or self.number, self.callers if callers is None else callers
        if self.touched.later(lambda: self.fill(self.last)):
            return
        wanted = self.search.get_text().strip().lower()
        typed = typed_number(wanted)
        digits = re.sub(r"\D", "", wanted) if typed else None
        shown, rows = [], self.everyone(talks)
        if typed and typed not in dict(rows):
            shown.append((typed, "New message", None, True, None))
        for number, entries in rows:
            said = " ".join(text for e in entries for _side, text in e["items"])
            if wanted and wanted not in f"{self.people.name(number)} {number} {said}".lower() and number != typed \
                    and not (digits and digits in re.sub(r"\D", "", number)):
                continue
            second, side = number if self.people.named(number) else "Added automatically", None
            if entries:
                when = entries[-1]["when"]
                day = history.day_label(when)
                second, side = contacts.last_line(entries[-1]), history.clock(when) if day == "Today" else day
            if number in self.callers:
                second, side = "Calling now", None
            shown.append((number, "Blocked" if self.people.blocked(number) else second, side, False, self.people.name(number)))
        self.show_rows(shown)
        self.mark(other)

    def show_rows(self, shown):
        """Only what is new or different is drawn; the rest stays, or moves."""
        kept = {what: self.drawn.pop(what, None) or self._row(*what[:4]) for what in shown}
        for row in self.drawn.values():
            self.talks.remove(row)
        for i, row in enumerate(kept.values()):
            if self.talks.get_row_at_index(i) is not row:
                if row.get_parent():
                    self.talks.remove(row)
                self.talks.insert(row, i)
        self.drawn = kept
