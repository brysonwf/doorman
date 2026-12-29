"""One screen or two. A phone's own screen shows one page at a time. A monitor shows both screens of a Surface Duo as one window: the
contacts on the left, the conversation on the right (2026-12-28). libadwaita's split view does it by the window's width, so a window made
narrow by hand, or moved to the phone, is the one-screen app again. How large text is: the desktop's setting, as for every program."""
from gi.repository import Adw, GLib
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


class Layout:
    def __init__(self, window, split, changed):
        """changed(): from one page to two, or back."""
        self.window, self.split = window, split
        window.set_size_request(340, 400)                     # breakpoints want to know the smallest
        split.set_min_sidebar_width(300)
        split.set_max_sidebar_width(PANEL[0])                 # a bigger window gives the rest to the conversation
        split.set_sidebar_width_fraction(.5)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(f"max-width: {NARROW}sp"))
        narrow.add_setter(split, "collapsed", True)
        window.add_breakpoint(narrow)
        split.connect("notify::collapsed", lambda *_: changed())
        self.opening, self.tries, self.timer = False, 0, None
        window.connect("realize", lambda *_: window.get_surface().connect("enter-monitor", self._look))
        window.connect("map", self._look)
        changed()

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
