"""The close button of the window (the same rule as in Porchlight)."""
from gi.repository import GLib


def own_screen(monitor):
    """The phone's own panel, not a monitor plugged into it."""
    return (monitor.get_connector() or "").startswith(("DSI", "eDP"))


def closable(header):
    """GTK's own close button while the window is on a monitor; none on the phone's own screen. Which buttons, and on which side:
    the desktop's setting for all programs."""
    def look():
        native = header.get_native()
        surface = native and native.get_surface()
        monitor = surface and header.get_display().get_monitor_at_surface(surface)
        if monitor:                                   # none while it is hidden
            header.set_show_start_title_buttons(not own_screen(monitor))
            header.set_show_end_title_buttons(not own_screen(monitor))
        return False

    def realized(_header):
        surface = header.get_native().get_surface()
        for signal in ("enter-monitor", "leave-monitor"):
            surface.connect(signal, lambda *_a: GLib.idle_add(look))
        GLib.idle_add(look)
    header.connect("realize", realized)
    return header
