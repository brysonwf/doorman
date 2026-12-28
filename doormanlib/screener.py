r"""The call flow, the same for every kind of line.
ringing -> pick up -> greeting -> caller presses 1 -> ring the owner -> taken (line.take) or sorry -> message
                                 \-> no key for wait_seconds -> beep -> record a message -> hang up
mode = text, a call becomes a text: picked up at once -> hello, recorded and written along from the first moment, while the phone
rings as it is set, until you take the call, dismiss it (the alert stops, the message goes on) or the caller hangs up.
The caller hanging up ends it at any point; only recorded messages are saved."""
import json, os, re, subprocess, time
from datetime import datetime
from gi.repository import GLib
from .util import log, command, stop_procs
from . import calllog, history, notice, reactions
from .config import load_config
from .live import Live
from .talkback import weave
from . import status

RUN = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
TAKE = os.path.join(RUN, "doorman-take")


class Screener:
    def __init__(self, cfg, conf=None):
        self.cfg, self.calls = cfg, {}
        self.messages = os.path.expanduser(cfg["messages"])
        os.makedirs(self.messages, exist_ok=True)
        self.live = Live(cfg)
        self.rung, self.conf = {}, conf                            # calls that just ring
        self.name, self.blocked = lambda number: number, lambda number: False      # the contacts, once there are any
        self.notices = notice.Notices(cfg, self.show)
        self.hush = lambda on: None                                # callapp's phone: the microphone off while Doorman has the caller
        self.carded = lambda: False                                # callapp: it shows a ringing call as a notification
        status.watch(self.calls)

    # ---- helpers ----
    def sound(self, name):
        return os.path.expanduser(self.cfg[name])

    def later(self, cid, seconds, fn):
        c = self.calls[cid]
        if c.get("timer"):
            GLib.source_remove(c["timer"])
        def fire():
            c.pop("timer", None)
            if cid in self.calls:
                fn(cid)
            return False
        c["timer"] = GLib.timeout_add(int(seconds * 1000), fire)

    def play(self, cid, name, then=None):
        """Play a sound to the caller; `then` runs when it ends, unless the call moved on meanwhile."""
        c = self.calls[cid]
        stage = c["stage"]
        def done():
            if then and cid in self.calls and self.calls[cid]["stage"] == stage:
                then(cid)
        c["line"].play(cid, self.sound(name), done)

    def who(self, number):
        return self.name(history.pretty(number))

    def notify(self, text, number=None, **more):
        self.notices.show(text, number, **more)

    def text(self, number, text):
        """A text came in."""
        text = reactions.notice(text)                  # "Liked ..." without the whole message again
        if text and not self.blocked(history.pretty(number)):
            self.notify(text, number, title=self.who(number))

    def show(self, number=None, token=None):
        """Your turn: the window with the call's buttons, or this number's conversation. token: from the tap that asked for it,
        without which some desktops keep a window behind the others. No tap: it leaves again after the call (visit.py)."""
        if self.cfg["open"].strip():
            try:
                words = command(self.cfg["open"])
                if token:                                          # systemd-run hands on only what it is told to
                    words[1:1] = [f"--setenv=XDG_ACTIVATION_TOKEN={token}"] if words[0] == "systemd-run" else []
                subprocess.Popen(words + ([f"sms:{number}"] if number else [] if token else ["call:now"]), stdin=subprocess.DEVNULL,
                                 env=os.environ | ({"XDG_ACTIVATION_TOKEN": token} if token else {}))
            except OSError as e:
                log(f"could not open the window: {e}")

    @staticmethod
    def take():
        open(TAKE, "w").close()

    @staticmethod
    def untake():
        """An old tap on Pick up is not for this call."""
        try:
            os.remove(TAKE)
        except FileNotFoundError:
            pass

    def dismiss(self, cid):
        """No more ringing for this call; Doorman goes on taking the message."""
        log(f"{self.calls[cid]['number']}: dismissed, Doorman goes on")
        self.calls[cid]["alerts"] = False

    # ---- events from the lines ----
    def incoming(self, line, cid, number):
        if cid in self.calls or cid in self.rung:
            return
        if number and self.blocked(history.pretty(number)):
            log(f"{line.name}: a blocked number, turned away")
            calllog.write(self.messages, {"line": line, "number": number}, "blocked")
            return line.hangup(cid)
        if not load_config(self.conf).getboolean("screen"):        # read each time: the switch works at once
            log(f"{line.name}: call from {number or 'unknown'}; screening is off, it rings")
            self.rung[cid] = {"line": line, "number": number or "unknown"}
            return self.show()
        texting = self.cfg["mode"].strip() == "text"
        self.calls[cid] = {"line": line, "number": number or "unknown", "stage": "ringing", "procs": [], "texting": texting,
                           "alerts": texting}
        if texting:
            self.untake()
            self.show()
        log(f"{line.name}: call from {number or 'unknown'}; picking up in {self.cfg['answer_seconds']}s")
        self.later(cid, self.cfg.getfloat("answer_seconds"), self.pick_up)

    def key(self, cid, digit):
        c = self.calls.get(cid)
        if not c or c["stage"] != "greeting" or digit != "1":
            return
        log(f"{c['number']} pressed 1: ringing the phone")
        c["pressed"] = True
        c["line"].stop(cid)
        c["stage"] = "ringing-owner"
        self.untake()
        if not self.carded():                                      # else the call itself is shown, with its buttons
            self.notify(f"{self.who(c['number'])} pressed 1: tap to pick up", c["number"])
        self.show()
        self.play(cid, "ringing")
        if self.cfg["ring"].strip():                               # else callapp rings
            c["procs"].append(subprocess.Popen(command(self.cfg["ring"], number=c["number"]), stdin=subprocess.DEVNULL))
        c["ring_until"] = time.time() + self.cfg.getfloat("ring_seconds")
        self.later(cid, 0.5, self.check_taken)

    def talking(self, cid):
        """A call Doorman left alone was answered."""
        if cid in self.rung:
            self.rung[cid]["since"] = time.time()

    def ended(self, cid):
        c = self.rung.pop(cid, None)
        if c:
            calllog.write(self.messages, c, f"you answered ({time.time() - c['since']:.0f} s)" if "since" in c else "missed call")
            if "since" not in c:
                self.notify(f"Missed call from {self.who(c['number'])}", c["number"])
        if cid in self.calls:
            log(f"{self.calls[cid]['number']} hung up")
            self.finish(cid, hang_up=False)

    def speak(self, cid, wav, done):
        """Your words to the caller. During the greeting they come instead of it, and then the caller's turn is recorded."""
        c = self.calls.get(cid)
        if not c or c["stage"] == "ringing":
            return False
        if c["stage"] != "recording":
            if c.get("timer"):
                GLib.source_remove(c.pop("timer"))
            stop_procs(c["procs"])
            c["line"].stop(cid)
            self.start_recording(cid)
        self.later(cid, self.cfg.getfloat("max_message_seconds"), lambda i: self.finish(i, hang_up=True))    # you are talking
        getattr(c["line"], "say", c["line"].play)(cid, wav, done)
        return True

    # ---- flow ----
    def pick_up(self, cid):
        c = self.calls[cid]
        if not c["line"].ringing(cid) or not c["line"].accept(cid):
            log(f"{c['number']}: answered elsewhere or gone, leaving it")
            calllog.write(self.messages, c, "not answered (picked up on the phone, or the caller was gone)")
            self.calls.pop(cid, None)
            return
        self.hush(True)
        self.later_watch(cid)
        if c["texting"]:
            c["answered"] = time.time()
            log(f"picked up {c['number']}; hello")
            self.start_recording(cid)
            getattr(c["line"], "say", c["line"].play)(cid, self.sound("hello"), lambda: None)
            return
        c.update(stage="greeting", answered=time.time())
        log(f"picked up {c['number']}; greeting")
        self.play(cid, "greeting", lambda i: self.later(i, self.cfg.getfloat("wait_seconds"), self.leave_message))

    def later_watch(self, cid):
        """Like picking up the old answering machine: Take (doorman --take) works at any point while Doorman
        has the call, not only after the caller pressed 1."""
        def watch():
            c = self.calls.get(cid)
            if not c:
                return False                     # the call ended
            if c["stage"] == "ringing-owner":
                return True                      # check_taken handles Take while your phone rings
            if os.path.exists(TAKE):
                self.picked_up(cid)
                return False
            return True
        GLib.timeout_add(500, watch)

    def picked_up(self, cid):
        c = self.calls.pop(cid)
        self.untake()
        self.hush(False)
        when = {"recording": "during the message"}.get(c["stage"], "before the message")
        log(f"you picked up {c['number']} {when}; stepping aside")
        if c.get("timer"):
            GLib.source_remove(c["timer"])
        Live.stop(c)
        stop_procs(c["procs"])
        c["line"].stop(cid)
        c["line"].take(cid)
        f = c.get("file")
        kept = f if f and os.path.exists(f) and os.path.getsize(f) > 0 else ""
        calllog.write(self.messages, c, f"you picked up {when}", os.path.basename(kept))

    def check_taken(self, cid):
        c = self.calls[cid]
        if os.path.exists(TAKE):
            self.untake()
            self.hush(False)
            log(f"you took the call from {c['number']}; stepping aside")
            calllog.write(self.messages, c, "you took the call")
            stop_procs(c["procs"])
            c["line"].stop(cid)
            c["line"].take(cid)
            self.calls.pop(cid, None)
        elif time.time() >= c["ring_until"]:
            log(f"not taken; {c['number']} can leave a message")
            stop_procs(c["procs"])
            c["line"].stop(cid)
            c["stage"] = "sorry"
            self.play(cid, "sorry", self.leave_message)
        else:
            self.later(cid, 0.5, self.check_taken)

    def leave_message(self, cid):
        c = self.calls.get(cid)
        if not c or c["stage"] in ("beep", "recording"):
            return
        c["stage"] = "beep"
        self.play(cid, "beep", self.start_recording)

    def start_recording(self, cid):
        c = self.calls[cid]
        c["stage"] = "recording"
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        c["file"] = os.path.join(self.messages, f"{stamp}_{re.sub(r'[^0-9+]', '', c['number']) or 'unknown'}.wav")
        c["recorded"] = time.time()
        log(f"recording message from {c['number']}")
        c["line"].record(cid, c["file"])
        self.live.start(c, c["file"])
        self.later(cid, self.cfg.getfloat("max_message_seconds"), lambda i: self.finish(i, hang_up=True))

    def finish(self, cid, hang_up):
        c = self.calls.pop(cid, None)
        if not c:
            return
        if c.get("timer"):
            GLib.source_remove(c["timer"])
        Live.stop(c)
        stop_procs(c["procs"])
        c["line"].stop(cid)
        self.hush(False)
        if hang_up:
            c["line"].hangup(cid)
        f = c.get("file")
        if f and os.path.exists(f) and os.path.getsize(f) > 0:
            meta = {"number": c["number"], "line": c["line"].name, "when": datetime.now().isoformat(timespec="seconds"),
                    "seconds": round(time.time() - c["recorded"]), "file": os.path.basename(f)}
            log(f"saved message from {c['number']}: {f}")
            calllog.transcribe(self.cfg, f, lambda text: self.message_done(c, f, meta, text))
        else:
            calllog.write(self.messages, c, {"greeting": "hung up during the greeting",
                                             "ringing-owner": "hung up while ringing you"}.get(c["stage"],
                                                                                              "hung up, no message"))

    def message_done(self, c, f, meta, text):
        """After the (optional) transcription: save the message's details, log the call, tell the owner."""
        text = weave(text or "", c.get("said", [])) or None
        if text:
            meta["text"] = text
            if not self.cfg.getboolean("keep_audio", fallback=False):
                os.remove(f)
                meta["file"] = None
        with open(f[:-4] + ".json", "w") as out:
            json.dump(meta, out, indent=1)
        calllog.write(self.messages, c, f"left a message ({meta['seconds']} s)", text or os.path.basename(f))
        who = self.who(c["number"])
        self.notify(f"Message from {who}: {text}" if text else f"New message from {who}", c["number"])
