"""The launch splash shared by Bryson's Linux phone apps: the app's name and "altbryson.com" over the window for
about 3 s, then it fades out (only at launch; never a permanent footer). Same file in each app.
Use: window.set_content(splash.wrap(content, "App name"))."""
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

SHOW_MS = 2400
FADE_MS = 600
CSS = b"""
.splash { background-color: @window_bg_color; }
.splash-name { font-size: 28pt; font-weight: 800; }
.splash-site { font-size: 12pt; opacity: 0.7; }
"""


def wrap(content, name):
    css = Gtk.CssProvider()
    css.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    overlay = Gtk.Overlay(child=content)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.FILL, halign=Gtk.Align.FILL)
    box.add_css_class("splash")
    inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.CENTER, vexpand=True)
    inner.append(Gtk.Label(label=name, css_classes=["splash-name"]))
    inner.append(Gtk.Label(label="altbryson.com", css_classes=["splash-site"]))
    box.append(inner)
    overlay.add_overlay(box)

    def fade():
        target = Adw.PropertyAnimationTarget.new(box, "opacity")
        anim = Adw.TimedAnimation(widget=box, value_from=1.0, value_to=0.0, duration=FADE_MS, target=target)
        anim.connect("done", lambda _a: overlay.remove_overlay(box))
        anim.play()
        return False
    GLib.timeout_add(SHOW_MS, fade)
    return overlay
