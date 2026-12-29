# SPDX-License-Identifier: GPL-2.0-or-later
"""What a finger needs and GTK does not do by itself (measured with a robot finger, 2026-12-29)."""
import time
from gi.repository import Gdk, GLib, Gtk
from . import closebutton

WANDER = 19              # points, 3 mm on a phone: a finger that moves less than this is a tap. GTK's 8 are 1.3 mm


def settle(window):
    """For the whole window: taps may wander, and the field being typed in stays in sight when the keyboard makes the window lower."""
    Gtk.Settings.get_default().set_property("gtk-dnd-drag-threshold", WANDER)

    def look():
        field = window.get_focus()
        page = isinstance(field, Gtk.Editable) and field.get_mapped() and field.get_ancestor(Gtk.Viewport)
        if page:
            page.scroll_to(field.get_ancestor(Gtk.ListBoxRow) or field, None)
        return False
    window.connect("realize", lambda *_: window.get_surface().connect("notify::height", lambda *_a: GLib.timeout_add(80, look)))


def handles(widget):
    if isinstance(widget, Gtk.WindowHandle):
        yield widget
    child = widget.get_first_child()
    while child:
        yield from handles(child)
        child = child.get_next_sibling()


def still(view):
    """The bars above and below a page move the window when they are dragged. A finger that taps one button there and then another is
    taken for such a drag, from the first to the second, and the tap is lost (GTK 4.18, seen on the wire 2026-12-29). On the phone's
    own screens nothing is to be moved: off there, on again on a monitor."""
    phases = {}

    def look(*_):
        native = view.get_native()
        surface = native and native.get_surface()
        monitor = surface and view.get_display().get_monitor_at_surface(surface)
        if not monitor:
            return False
        for handle in handles(view):
            for watch in list(handle.observe_controllers()):
                phase = phases.setdefault(watch, watch.get_propagation_phase())
                watch.set_propagation_phase(Gtk.PropagationPhase.NONE if closebutton.own_screen(monitor) else phase)
        return False

    def realized(_view):
        surface = view.get_native().get_surface()
        for signal in ("enter-monitor", "leave-monitor"):
            surface.connect(signal, lambda *_a: GLib.idle_add(look))
        GLib.idle_add(look)
    view.connect("realize", realized)
    view.connect("map", look)


def once(do, seconds=.8):
    """Two quick taps are one."""
    last = [0.0]

    def tapped(*args):
        if time.monotonic() - last[0] > seconds:
            last[0] = time.monotonic()
            do(*args)
    return tapped


class Touched:
    """Is a finger on this widget? later(what): now if not, else once it is gone, so nothing moves away from under it."""
    def __init__(self, widget):
        self.on, self.waiting = False, None
        watch = Gtk.EventControllerLegacy(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        watch.connect("event", self._event)
        widget.add_controller(watch)

    def _event(self, watch, _event):
        event = watch.get_current_event()                     # PyGObject hands over None as the argument
        kind = event.get_event_type() if event else None
        if kind in (Gdk.EventType.TOUCH_BEGIN, Gdk.EventType.BUTTON_PRESS):
            self.on = True
        elif kind in (Gdk.EventType.TOUCH_END, Gdk.EventType.TOUCH_CANCEL, Gdk.EventType.BUTTON_RELEASE) and self.on:
            self.on = False
            GLib.timeout_add(50, self._go)                    # the tap itself comes first
        return False

    def _go(self):
        do, self.waiting = self.waiting, None
        if do and not self.on:
            do()
        elif do:
            self.waiting = do
        return False

    def later(self, do):
        if self.on:
            self.waiting = do
        return self.on
