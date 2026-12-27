"""The launch splash shared by altbryson.com's Linux phone apps: the app's name and "altbryson.com" over the window for
about 1.2 s, then it fades out; a tap dismisses it at once (only at launch; never a permanent footer).
Same file in each app.
Use: window.set_content(splash.wrap(content, "App name"))."""
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

SHOW_MS = 1200
FADE_MS = 300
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

    state = {"gone": False}

    def gone(*_a):
        if not state["gone"]:
            state["gone"] = True
            overlay.remove_overlay(box)

    def fade():
        if state["gone"]:
            return False
        target = Adw.PropertyAnimationTarget.new(box, "opacity")
        anim = Adw.TimedAnimation(widget=box, value_from=1.0, value_to=0.0, duration=FADE_MS, target=target)
        anim.connect("done", gone)
        anim.play()
        return False
    tap = Gtk.GestureClick()
    tap.connect("pressed", gone)                  # a tap: away at once
    box.add_controller(tap)

    def shown(*_a):                               # counted from when it is SEEN: the window may be made ready hidden
        if not state.get("timed"):
            state["timed"] = True
            GLib.timeout_add(SHOW_MS, fade)
    box.connect("map", shown)
    return overlay


def save_png(widget, path):
    paintable = Gtk.WidgetPaintable.new(widget)
    snap = Gtk.Snapshot()
    paintable.snapshot(snap, widget.get_width(), widget.get_height())
    node = snap.to_node()
    if node is None:                                          # not drawn yet
        return False
    widget.get_native().get_renderer().render_texture(node, None).save_to_png(path)
    return True


def title(name, icon):
    """For a header bar: the app's icon beside its name. Too long a name is shortened, the icon stays. Same in Doorman and Porchlight."""
    box = Gtk.Box(halign=Gtk.Align.CENTER)              # the title brings its own margin
    box.append(Gtk.Image(icon_name=icon, pixel_size=24, accessible_role=Gtk.AccessibleRole.PRESENTATION))
    box.append(Adw.WindowTitle(title=name))
    return box
