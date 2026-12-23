"""You type, Doorman says it to the caller it has on the line (`speak`: a local text-to-speech command).
The window asks over the session bus: app.doorman, /app/doorman, app.doorman.Caller.Say(number, text)."""
import os, re, subprocess, tempfile, time
from gi.repository import Gio, GLib
from .util import log, command

NAME, PATH, CALLER = "app.doorman", "/app/doorman", "app.doorman.Caller"
XML = f"""<node><interface name="{CALLER}"><method name="Say"><arg type="s" name="number" direction="in"/>
<arg type="s" name="text" direction="in"/></method></interface></node>"""


def weave(heard, said):
    """The caller's words with yours where you said them. said: [(how many words were heard by then, text)]."""
    words, out, at = heard.split(), [], 0
    for upto, text in said:
        upto = max(at, min(upto, len(words)))
        out += words[at:upto] + [f"\u27e6{text}\u27e7"]
        at = upto
    return " ".join(out + words[at:])


def unweave(text):
    """[("them" | "you", words)] of a woven text."""
    out = []
    for part in re.split("(\u27e6[^\u27e7]*\u27e7)", text):
        if part.strip():
            out.append(("you", part[1:-1]) if part[0] == "\u27e6" else ("them", part.strip()))
    return out


class TalkBack:
    def __init__(self, screener, bus):
        self.s, self.busy, self.queue = screener, False, []
        bus.register_object(PATH, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], self._asked, None, None)
        Gio.bus_own_name_on_connection(bus, NAME, Gio.BusNameOwnerFlags.NONE, None, None)

    def _asked(self, _b, _s, _p, _i, _m, args, call):
        problem = self.say(*args.unpack())
        if problem:
            return call.return_dbus_error("app.doorman.Error", problem)
        call.return_value(None)

    def say(self, number, text):
        """Returns what is wrong, or None."""
        text = " ".join(text.replace("\u27e6", "(").replace("\u27e7", ")").split())
        from .history import pretty                    # history reads what this writes
        cid = next((i for i, c in self.s.calls.items() if pretty(c["number"]) == number), None)
        if cid is None or self.s.calls[cid]["stage"] == "ringing":
            return "Doorman has no caller with this number on the line"
        if not self.s.cfg["speak"].strip():
            return "Doorman has no voice (speak, in its settings file)"
        c = self.s.calls[cid]
        c.setdefault("said", []).append((len(c.get("heard", "").split()), text))
        self.queue.append((cid, text))
        self._next()

    def _next(self):
        if self.busy or not self.queue:
            return
        cid, text = self.queue.pop(0)
        if cid not in self.s.calls:
            return self._next()
        fd, wav = tempfile.mkstemp(suffix=".wav", dir=os.environ.get("XDG_RUNTIME_DIR"))
        os.close(fd)
        try:
            p = subprocess.Popen(command(self.s.cfg["speak"], text=text, file=wav), stdin=subprocess.DEVNULL)
        except OSError as e:
            log(f"no voice: {e}")
            return os.remove(wav)
        self.busy, began = True, time.time()

        def over():
            self.busy = False
            log(f"your reply to {self.s.calls[cid]['number']} was said" if cid in self.s.calls else "the caller hung up during your reply")
            if os.path.exists(wav):
                os.remove(wav)
            self._next()

        def made(_pid, status):
            p.returncode = status
            if not status and self.s.speak(cid, wav, over):
                return log(f"saying your reply, {time.time() - began:.1f} s after you sent it")
            log(f"your reply was NOT said: {'no voice' if status else 'no caller on the line'}")
            self.busy = False
            if os.path.exists(wav):
                os.remove(wav)
            self._next()
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid, made)


def ask(number, text, done):
    """From the window: done(None), or done(what went wrong)."""
    def got(bus, result):
        try:
            bus.call_finish(result)
            done(None)
        except GLib.Error as e:
            done(Gio.DBusError.strip_remote_error(e) and e.message)
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    bus.call(NAME, PATH, CALLER, "Say", GLib.Variant("(ss)", (number, text)), None,
             Gio.DBusCallFlags.NO_AUTO_START, 10000, None, got)
