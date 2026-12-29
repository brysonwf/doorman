"""Picture messages, through mmsd-tng (org.ofono.mms on the session bus). Doorman keeps what arrives: the words as a text,
each picture as a file in <messages>/pictures with its file:// address as a text of its own."""
import mimetypes, os, re
from gi.repository import Gio, GLib
from . import texts
from .util import log

MMS, SERVICE, MESSAGE = "org.ofono.mms", "org.ofono.mms.Service", "org.ofono.mms.Message"


def parts(folder, props, stamp):
    """Saves the pictures; returns the texts to write down, the words last."""
    words, files = [], []
    for i, (_id, kind, path, offset, length) in enumerate(props.get("Attachments", [])):
        kind = kind.split(";")[0].strip().lower()
        if kind == "application/smil":
            continue
        try:
            with open(path, "rb") as f:
                f.seek(offset)
                data = f.read(length)
        except OSError as e:
            log(f"picture message: {e}")
            continue
        if kind == "text/plain":
            words.append(data.decode("utf-8", "replace").strip("\0 \n"))
            continue
        os.makedirs(folder, mode=0o700, exist_ok=True)
        name = os.path.join(folder, f"{stamp}_{i}{mimetypes.guess_extension(kind) or '.bin'}")
        with open(name, "wb") as f:
            f.write(data)
        files.append("file://" + name)
    return files + [w for w in [props.get("Subject", ""), *words] if w]


class Watcher:
    def __init__(self, bus, messages, arrived, failed):
        """arrived(number, words); failed(): one of yours did not get out. mmsd-tng tries for three hours before it says so."""
        self.bus, self.messages, self.arrived, self.failed, self.done = bus, messages, arrived, failed, set()
        bus.signal_subscribe(None, MESSAGE, "PropertyChanged", None, None, Gio.DBusSignalFlags.NONE,
                             lambda _b, _s, path, _i, _n, args: self.changed(path, *args.unpack()))
        bus.signal_subscribe(None, SERVICE, "MessageAdded", None, None, Gio.DBusSignalFlags.NONE,
                             lambda _b, _s, service, _i, _n, args: self.take(*args.unpack()))
        bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", None, MMS,
                             Gio.DBusSignalFlags.NONE, lambda *_: self.look())
        self.look()

    def _call(self, path, interface, method, then=None):
        def got(bus, result):
            try:
                out = bus.call_finish(result).unpack()
            except GLib.Error as e:
                return None if "ServiceUnknown" in e.message else log(f"picture messages: {e.message}")
            if then:
                then(*out)
        self.bus.call(MMS, path, interface, method, None, None, Gio.DBusCallFlags.NO_AUTO_START, 20000, None, got)

    def look(self):
        """What came in while Doorman was not running."""
        def services(found):
            for path, _props in found:
                self._call(path, SERVICE, "GetMessages", lambda messages: [self.take(*m) for m in messages])
        self._call("/org/ofono/mms", "org.ofono.mms.Manager", "GetServices", services)

    def changed(self, path, name, value):
        if (name.lower(), value) == ("status", "sending_failed") and path not in self.done:
            self.done.add(path)
            log("picture message: not sent")
            self.failed()
            self._call(path, MESSAGE, "Delete")               # or it would be told again at the next start

    def take(self, path, props):
        self.changed(path, "status", props.get("Status"))
        if props.get("Status") == "sent":
            return self._call(path, MESSAGE, "Delete")        # one of yours; it is in the conversation
        if props.get("Status") != "received" or path in self.done:
            return
        self.done.add(path)
        number = props.get("Sender", "").split("/")[0]
        stamp = re.sub(r"\W", "", props.get("Date", ""))[:15] + "_" + os.path.basename(path)[-8:]
        found = parts(os.path.join(self.messages, "pictures"), props, stamp)
        for text in found:
            texts.write(self.messages, "in", number, text)
        log(f"picture message from {number}: {len(found)} parts")
        if found:
            self.arrived(number, found[-1] if not found[-1].startswith("file://") else "A picture")
            self._call(path, MESSAGE, "Delete")               # it is kept here now


def send(number, path, done, handed=lambda: None, bus=None):
    """One picture. handed(): mmsd-tng has it and goes on trying by itself, for hours. done(None): it is sent; or done(what went wrong)."""
    kind = mimetypes.guess_type(path)[0] or "application/octet-stream"
    try:
        bus = bus or Gio.bus_get_sync(Gio.BusType.SESSION)
    except GLib.Error as e:
        return done(e.message)

    def sent(bus, result):
        try:
            message = bus.call_finish(result).unpack()[0]
        except GLib.Error as e:
            return done(e.message)
        handed()

        def told(_b, _s, _p, _i, _n, args):
            name, value = args.unpack()
            if name.lower() == "status" and value in ("sent", "sending_failed"):
                bus.signal_unsubscribe(watch)
                done(None if value == "sent" else "The network did not take the picture")
        watch = bus.signal_subscribe(None, MESSAGE, "PropertyChanged", message, None, Gio.DBusSignalFlags.NONE, told)

    def services(bus, result):
        try:
            found = bus.call_finish(result).unpack()[0]
        except GLib.Error as e:
            return done(e.message)
        if not found:
            return done("Picture messages are not set up on this phone")
        args = GLib.Variant("(asva(sss))", ([texts.dialable(number)], GLib.Variant("s", ""), [("1", kind, path)]))
        bus.call(MMS, found[0][0], SERVICE, "SendMessage", args, None, Gio.DBusCallFlags.NONE, 60000, None, sent)
    bus.call(MMS, "/org/ofono/mms", "org.ofono.mms.Manager", "GetServices", None, None, Gio.DBusCallFlags.NONE,
             10000, None, services)
