"""One screen or two. A phone's own screen shows one page at a time. A monitor shows both screens of a Surface Duo as one window: the
contacts on the left, the conversation on the right (2026-12-28). The window's width decides, so a window made
narrow by hand, or moved to the phone, is the one-screen app again. How large text is: the desktop's setting, as for every program."""
from gi.repository import Adw, GLib, Gtk
from .closebutton import own_screen

PANEL = 508, 714            # one screen of a Surface Duo 2, in points: 1344 x 1892 pixels at scale 2.65
NARROW = 799                # up to here one page at a time (in sp: it grows with the text)


def wide(monitor):
    """Room for both screens?"""
    room = monitor.get_geometry()
    return not own_screen(monitor) and room.width >= 2 * PANEL[0] and room.height >= PANEL[1]


def both(display):
    """The phone's own two screens side by side, and no monitor: KWin's script packaging/two-panels lays the window over both."""
    rooms = sorted((m.get_geometry() for m in display.get_monitors() if own_screen(m)), key=lambda r: r.x)
    return len(rooms) == 2 == len(display.get_monitors()) and rooms[0].y == rooms[1].y and abs(rooms[0].x + rooms[0].width - rooms[1].x) < 2


def expected(display):
    """The monitor it will open on: a window cannot know, but one plugged into the phone is the main desktop."""
    monitors = list(display.get_monitors())
    return next((m for m in monitors if wide(m)), monitors[0] if monitors else None)


class Frame(Gtk.Widget):
    """Holds everything in the window. For the moment in which two pages stand in the width of one, they are cut off and not refused."""
    def __init__(self, child):
        super().__init__(overflow=Gtk.Overflow.HIDDEN)
        self.child, self.least = child, 340
        child.set_parent(self)

    def ask(self, width):
        """The least width: over both screens it is both, or GTK would take no more than one."""
        if width != self.least:
            self.least = width
            self.queue_resize()

    def do_measure(self, orientation, for_size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            return self.least, max(self.least, self.child.measure(orientation, -1)[1]), -1, -1
        return self.child.measure(orientation, max(for_size, self.child.measure(Gtk.Orientation.HORIZONTAL, -1)[0]) if for_size >= 0 else -1)

    def do_size_allocate(self, width, height, _baseline):
        self.child.allocate(max(width, self.child.measure(Gtk.Orientation.HORIZONTAL, -1)[0]), height, -1, None)

    def do_dispose(self):
        if self.child:
            self.child.unparent()
            self.child = None


class Layout:
    def __init__(self, window, split, changed):
        """changed(): from one page to two, or back."""
        self.window, self.split = window, split
        window.set_size_request(340, 400)
        split.set_min_sidebar_width(300)
        split.set_max_sidebar_width(PANEL[0])                 # a bigger window gives the rest to the conversation
        split.set_sidebar_width_fraction(.5)
        split.connect("notify::collapsed", lambda *_: changed())
        self.opening, self.tries, self.timer, self.narrow = False, 0, None, False
        window.connect("realize", self._realized)
        window.connect("map", self._look)
        window.connect("map", lambda *_: GLib.idle_add(self._spread))
        for what in ("maximized", "fullscreened"):
            window.connect("notify::" + what, lambda *_: GLib.idle_add(self._spread))
        window.get_display().get_monitors().connect("items-changed", lambda *_: GLib.idle_add(self._spread))
        changed()

    def _spread(self, *_):
        """KWin's script maximizes the window in its height only when it is to lie over both screens; fully on one of them."""
        window, frame = self.window, self.window.get_content()
        rooms = [m.get_geometry().width for m in window.get_display().get_monitors()]
        over = window.get_mapped() and both(window.get_display()) and not window.is_maximized() and not window.is_fullscreen()
        (window.add_css_class if over else window.remove_css_class)("over")
        if isinstance(frame, Frame):
            frame.ask(sum(rooms) if over else 340)
        return False

    def _realized(self, window):
        window.get_surface().connect("enter-monitor", self._look)
        window.get_surface().connect("layout", self._pages)

    def _pages(self, _surface, width, _height):
        """One page or two. Not an Adw.Breakpoint: that hides everything for a moment, and the cursor jumps to the first field. Over both
        screens KWin makes the window one screen wide for a moment whenever the phone's keyboard comes or goes, and the script makes it
        wide again: wait for that, or what was meant for the message is typed into the search."""
        phone = both(self.window.get_display())               # there the hinge decides, also with large text
        narrow = width <= (NARROW if phone else Adw.LengthUnit.to_px(Adw.LengthUnit.SP, NARROW, self.window.get_settings()))
        if narrow == self.narrow:
            return
        self.narrow = narrow
        if narrow and phone and self.window.get_mapped():
            GLib.timeout_add(350, lambda: self.split.set_collapsed(self.narrow) and False)
        else:
            self.split.set_collapsed(narrow)

    def size(self, monitor):
        width, height = PANEL
        if monitor and wide(monitor):
            width *= 2
        return width, height

    def as_new(self):
        """Every opening as big as the first one: GTK keeps the last size."""
        monitor = expected(self.window.get_display())
        self.window.unmaximize()
        self.opening, self.tries = True, 0
        self.window.set_default_size(*self.size(monitor))

    def _look(self, *_):
        """It opened, or came to another monitor. While it opens it can touch the wrong one for a moment: wait until it has settled."""
        if self.timer:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(300, self._settled)

    def _settled(self):
        self.timer = None
        surface = self.window.get_mapped() and self.window.get_surface()
        monitor = surface and self.window.get_display().get_monitor_at_surface(surface)
        if not monitor:                                       # closed meanwhile
            return False
        if own_screen(monitor) and self.window.get_width() > PANEL[0] and not both(self.window.get_display()):                      # no room for two
            self.window.set_default_size(*PANEL)
        elif self.opening and self.tries < 2 and wide(monitor) and self.window.get_width() < self.size(monitor)[0] - 20:
            self._again(self.size(monitor))                   # 20: X11's frame takes 10
            return False
        self.opening = False                                  # from here on its size is the owner's
        return False

    def _again(self, size):
        """KWin tells a new window the limits of the screen used last. Was that the phone's own, and the window then came up on the
        monitor, it is as small as the phone. Its next opening is measured by the monitor, for that is the screen used last now."""
        self.tries += 1
        self.window.set_visible(False)
        self.window.set_default_size(*size)
        self.window.present()
