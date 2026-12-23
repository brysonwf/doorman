"""Live transcript while the caller leaves a message (Bryson 2026-12-17: "see the transcription as it's happening").
Every live_seconds, the message recorded so far is copied, its WAV header fixed (the recorder only finishes it at
the end) and run through the same local transcribe command; the text goes to $XDG_RUNTIME_DIR/doorman-live.txt
(for any screen to show) and to one notification that keeps updating (live_notify)."""
import os, shutil, struct, subprocess, time
from gi.repository import GLib
from .util import log, command, wav_seconds

RUN = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
LIVE_TEXT = os.path.join(RUN, "doorman-live.txt")


def fix_wav(path):
    """A WAV still being written has placeholder sizes; set them from the file's real length."""
    with open(path, "r+b") as f:
        data = bytearray(f.read())
        if data[:4] != b"RIFF" or (i := data.find(b"data", 12)) < 0:
            return
        struct.pack_into("<I", data, 4, len(data) - 8)
        struct.pack_into("<I", data, i + 4, len(data) - i - 8)
        f.seek(0)
        f.write(data)


def short_window(cmd, seconds):
    """whisper.cpp always works through 30 s of sound, also for 3 s of speech; -ac cuts that (50 steps a second)."""
    if os.path.basename(cmd[0]) not in ("whisper-cli", "whisper-cpp") or "-ac" in cmd or seconds > 24:
        return cmd
    return cmd + ["-ac", str(int(seconds * 50) + 256)]


class Live:
    def __init__(self, cfg):
        self.cfg = cfg

    def start(self, c, wav):
        if not self.cfg.get("transcribe", "").strip() or not self.cfg.getboolean("live_transcript", fallback=True):
            return
        c["live"] = GLib.timeout_add(int(self.cfg.getfloat("live_seconds", fallback=2) * 1000), self.tick, c, wav)

    def tick(self, c, wav):
        if c.get("stage") != "recording":
            c.pop("live", None)
            return False
        if c.get("live_busy") or not os.path.exists(wav):
            return True
        snap = wav[:-4] + ".live.wav"
        shutil.copyfile(wav, snap)
        fix_wav(snap)
        try:
            cmd = short_window(command(self.cfg["transcribe"], file=snap, base=snap[:-4]), wav_seconds(snap) + 1)
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            log(f"live transcript did not start: {e}")
            return False
        c["live_busy"] = True
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid, lambda _pid, st: self.show(c, snap, p, st))
        return True

    def show(self, c, snap, p, status):
        p.returncode = status
        c["live_busy"] = False
        try:
            with open(snap[:-4] + ".txt") as f:
                text = " ".join(f.read().split())
        except OSError:
            text = ""
        for leftover in (snap, snap[:-4] + ".txt"):
            if os.path.exists(leftover):
                os.remove(leftover)
        if not text or c.get("stage") != "recording":
            return
        if not c.get("heard"):
            log(f"live text: first words {time.time() - c['recorded']:.1f} s into the message")
        c["heard"] = text
        with open(LIVE_TEXT, "w") as f:
            f.write(f"{c['number']}: {text}\n")
        if self.cfg["live_notify"].strip():
            subprocess.Popen(command(self.cfg["live_notify"], number=c["number"], text=text), stdin=subprocess.DEVNULL)

    @staticmethod
    def stop(c):
        if c.get("live"):
            GLib.source_remove(c.pop("live"))
        if os.path.exists(LIVE_TEXT):
            os.remove(LIVE_TEXT)
