"""An icon in the desktop's tray, the standard way (StatusNotifierItem, with com.canonical.dbusmenu for the right click). Doorman and
Porchlight share this file. Debian's ready libraries for it want GTK 2 or 3, which does not go into one program with GTK 4; this needs
only the session bus. Where nothing shows a tray (a phone's own shell) it waits quietly, and it comes back with a restarted panel."""
import os, time
from gi.repository import Gio, GLib

WATCHER, ITEM, MENU = "org.kde.StatusNotifierWatcher", "org.kde.StatusNotifierItem", "com.canonical.dbusmenu"
PATH, MENU_PATH = "/StatusNotifierItem", "/MenuBar"
PROPS = {"Category": "s", "Id": "s", "Title": "s", "Status": "s", "WindowId": "i", "IconName": "s", "IconThemePath": "s",
         "OverlayIconName": "s", "AttentionIconName": "s", "ToolTip": "(sa(iiay)ss)", "ItemIsMenu": "b", "Menu": "o"}
MENU_PROPS = {"Version": GLib.Variant("u", 3), "TextDirection": GLib.Variant("s", "ltr"), "Status": GLib.Variant("s", "normal"),
              "IconThemePath": GLib.Variant("as", [])}


def method(name, takes="", gives=""):
    args = "".join(f'<arg type="{t}" direction="in"/>' for t in takes.split()) + "".join(f'<arg type="{t}" direction="out"/>'
                                                                                        for t in gives.split())
    return f'<method name="{name}">{args}</method>'


XML = f"""<node><interface name="{ITEM}">
{"".join(f'<property name="{k}" type="{t}" access="read"/>' for k, t in PROPS.items())}
{method("Activate", "i i")}{method("SecondaryActivate", "i i")}{method("ContextMenu", "i i")}{method("Scroll", "i s")}
{method("ProvideXdgActivationToken", "s")}<signal name="NewIcon"/><signal name="NewToolTip"/>
</interface><interface name="{MENU}">
{"".join(f'<property name="{k}" type="{v.get_type_string()}" access="read"/>' for k, v in MENU_PROPS.items())}
{method("GetLayout", "i i as", "u (ia{sv}av)")}{method("GetGroupProperties", "ai as", "a(ia{sv})")}{method("GetProperty", "i s", "v")}
{method("Event", "i s v u")}{method("EventGroup", "a(isvu)", "ai")}{method("AboutToShow", "i", "b")}
{method("AboutToShowGroup", "ai", "ai ai")}
</interface></node>"""


class Front:
    """Is the window in front? Also a moment after it was: some panels take the focus with the click on the icon."""
    def __init__(self, window):
        self.window, self.left = window, 0
        window.connect("notify::is-active", self._change)

    def _change(self, window, _what):
        self.left = 0 if window.is_active() else time.monotonic()

    def now(self):
        return self.window.get_visible() and (self.window.is_active() or time.monotonic() - self.left < .5)


class Tray:
    def __init__(self, bus, name, title, icons, menu, category="Communications", click=None):
        """icons: (nothing new, something new); menu: [(label, function)], and a click on the icon does click, or else the first one.
        Each function gets the desktop's activation token, or None: with it a window may come to the front."""
        self.bus, self.name, self.title, self.icons, self.category = bus, name, title, icons, category
        self.menu, self.new, self.token, self.objects, self.own, self.watch = menu, False, None, [], 0, 0
        self.service = f"{ITEM}-{os.getpid()}-1"
        self.click = click or menu[0][1]
        self.nodes = Gio.DBusNodeInfo.new_for_xml(XML)

    def show(self):
        if self.own:
            return
        for path, interface, get in ((PATH, ITEM, self._get), (MENU_PATH, MENU, lambda *a: MENU_PROPS[a[4]])):
            self.objects.append(self.bus.register_object(path, self.nodes.lookup_interface(interface), self._called, get, None))
        self.own = Gio.bus_own_name_on_connection(self.bus, self.service, Gio.BusNameOwnerFlags.NONE, self._named, None)

    def _named(self, *_a):
        self.watch = self.watch or Gio.bus_watch_name_on_connection(self.bus, WATCHER, Gio.BusNameWatcherFlags.NONE, self._there, None)

    def _there(self, bus, *_a):
        bus.call(WATCHER, "/StatusNotifierWatcher", WATCHER, "RegisterStatusNotifierItem", GLib.Variant("(s)", (self.service,)),
                 None, Gio.DBusCallFlags.NONE, 5000, None, None)

    def hide(self):
        if self.watch:
            Gio.bus_unwatch_name(self.watch)
        if self.own:
            Gio.bus_unown_name(self.own)
        for number in self.objects:
            self.bus.unregister_object(number)
        self.watch, self.own, self.objects = 0, 0, []

    def set(self, new):
        """Something new, or not."""
        if new != self.new:
            self.new = new
            for signal in ("NewIcon", "NewToolTip") if self.own else ():
                self.bus.emit_signal(None, PATH, ITEM, signal, None)

    # ---- what the desktop asks ----
    def _get(self, _bus, _sender, _path, _interface, key):
        value = {"Category": self.category, "Id": self.name, "Title": self.title, "Status": "Active", "WindowId": 0,
                 "IconName": self.icons[self.new], "ToolTip": ("", [], self.title, "Something new" if self.new else ""),
                 "ItemIsMenu": False, "Menu": MENU_PATH}.get(key, "")
        return GLib.Variant(PROPS[key], value)

    def _item(self, number, wanted=()):
        props = {"children-display": GLib.Variant("s", "submenu")} if number == 0 else \
            {"label": GLib.Variant("s", self.menu[number - 1][0])} if number <= len(self.menu) else {}
        return {k: v for k, v in props.items() if not wanted or k in wanted}

    def _called(self, _bus, _sender, _path, _interface, name, args, call):
        a, out = args.unpack(), None
        if name == "ProvideXdgActivationToken":
            self.token = a[0]
        elif name in ("Activate", "SecondaryActivate"):
            self._do(self.click)
        elif name == "GetLayout":
            rows = [] if a[0] or a[1] == 0 else [GLib.Variant("(ia{sv}av)", (i + 1, self._item(i + 1), [])) for i in range(len(self.menu))]
            out = GLib.Variant("(u(ia{sv}av))", (1, (a[0], self._item(a[0], a[2]), rows)))
        elif name == "GetGroupProperties":
            out = GLib.Variant("(a(ia{sv}))", ([(i, self._item(i, a[1])) for i in a[0] or range(len(self.menu) + 1)],))
        elif name == "GetProperty":
            out = GLib.Variant("(v)", (self._item(a[0]).get(a[1], GLib.Variant("s", "")),))
        elif name in ("Event", "EventGroup"):
            for number, kind, *_more in [a] if name == "Event" else a[0]:
                if kind == "clicked" and 0 < number <= len(self.menu):
                    self._do(self.menu[number - 1][1])
            out = GLib.Variant("(ai)", ([],)) if name == "EventGroup" else None
        elif name == "AboutToShow":
            out = GLib.Variant("(b)", (False,))
        elif name == "AboutToShowGroup":
            out = GLib.Variant("(aiai)", ([], []))
        call.return_value(out)

    def _do(self, function):
        token, self.token = self.token, None
        GLib.idle_add(lambda: function(token) and False)
