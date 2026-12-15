"""SIP calls through baresip (a small SIP phone), driven over its ctrl_tcp port (JSON in netstrings).
baresip needs: module_app menu.so + ctrl_tcp.so, module aufile.so, an account, and `audio_source aufile,<silence>`.
Sounds: `/ausrc aufile,<file>` plays a file to the caller (switched back to silence before it ends, because baresip hangs
up at the end of a file); `/auplay aufile,<file>` records the caller. baresip plays to one call at a time."""
import json, os, re, socket
from gi.repository import GLib
from .util import log, wav_seconds, make_silence


class SipLine:
    name = "sip"

    def __init__(self, screener, cfg):
        self.s, self.cfg = screener, cfg
        host, port = cfg["sip_control"].rsplit(":", 1)
        self.addr, self.buf, self.sock, self.state, self.timers = (host, int(port)), b"", None, {}, {}
        self.silence = make_silence(os.path.expanduser(cfg["sip_silence"]))
        self.discard = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "doorman-discard.wav")
        self._connect()

    # ---- control connection ----
    def _connect(self):
        try:
            self.sock = socket.create_connection(self.addr, timeout=3)
            self.sock.setblocking(False)
            GLib.io_add_watch(self.sock.fileno(), GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self._readable)
            log(f"sip: connected to baresip at {self.addr[0]}:{self.addr[1]}")
        except OSError as e:
            log(f"sip: baresip not reachable ({e}); retrying in 5s")
            self.sock = None
            GLib.timeout_add_seconds(5, lambda: self._connect() and False)

    def _send(self, cmd, params=""):
        if not self.sock:
            return log(f"sip: not connected, dropped {cmd}")
        m = json.dumps({"command": cmd, "params": params, "token": cmd}).encode()
        try:
            self.sock.sendall(str(len(m)).encode() + b":" + m + b",")
        except OSError as e:
            log(f"sip: send failed: {e}")

    def _readable(self, _fd, cond):
        try:
            data = self.sock.recv(65536)
        except BlockingIOError:
            return True
        except OSError:
            data = b""
        if not data or cond & (GLib.IO_HUP | GLib.IO_ERR):
            log("sip: baresip closed the connection; reconnecting")
            self.sock.close(); self.sock = None
            GLib.timeout_add_seconds(5, lambda: self._connect() and False)
            return False
        self.buf += data
        while b":" in self.buf:
            n, rest = self.buf.split(b":", 1)
            if not n.isdigit() or len(rest) < int(n) + 1:
                break
            self._event(json.loads(rest[:int(n)])); self.buf = rest[int(n) + 1:]
        return True

    def _event(self, e):
        if e.get("response") and str(e.get("ok")).lower() == "false":
            return log(f"sip: baresip said: {e.get('data', '').strip()}")
        cid, kind = "sip:" + str(e.get("id", "")), e.get("type")
        if kind == "CALL_INCOMING":
            self.state[cid] = "ringing"
            m = re.match(r"sips?:([^@;>]+)", e.get("peeruri", ""))
            self.s.incoming(self, cid, m.group(1) if m else e.get("peerdisplayname", "unknown"))
        elif kind == "CALL_ESTABLISHED":
            self.state[cid] = "active"
        elif kind == "CALL_DTMF_START":
            self.s.key(cid, str(e.get("param", "")))
        elif kind == "CALL_CLOSED":
            self.state.pop(cid, None)
            self.s.ended(cid)

    # ---- line API ----
    def ringing(self, cid):
        return self.state.get(cid) == "ringing"

    def accept(self, cid):
        self._send("accept")
        return True

    def hangup(self, cid):
        self._send("hangup")

    def play(self, cid, path, done):
        secs = wav_seconds(path)
        if not secs:
            log(f"no sound at {path}; skipping it")
            return GLib.idle_add(lambda: done() and False)
        self._send("ausrc", f"aufile,{path}")
        def end():
            self.timers.pop(cid, None)
            self._send("ausrc", f"aufile,{self.silence}")
            done()
            return False
        self.timers[cid] = GLib.timeout_add(max(int(secs * 1000) - 150, 50), end)

    def record(self, cid, path):
        self._send("auplay", f"aufile,{path}")

    def stop(self, cid):
        t = self.timers.pop(cid, None)
        if t:
            GLib.source_remove(t)
        if cid in self.state:
            self._send("ausrc", f"aufile,{self.silence}")
            self._send("auplay", f"aufile,{self.discard}")

    def take(self, cid):
        """You take the call on this device: switch baresip to the real mic and speaker."""
        self._send("ausrc", self.cfg["sip_talk_source"])
        self._send("auplay", self.cfg["sip_talk_player"])
