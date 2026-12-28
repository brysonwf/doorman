"""What Doorman did with each call, and messages as text.
calls.log (in the messages folder): one tab-separated line per call: time, line, number, outcome, detail
(the message's text, or its file).
transcribe: a local speech-to-text command (e.g. whisper.cpp), run after the call; with keep_audio = no the
recording is deleted once its text is saved ("can it convert to text? Locally"). If there is no text, the
audio is always kept, so a message is never lost."""
import os, re, subprocess
from datetime import datetime
from gi.repository import GLib
from .util import log, command


def write(messages, c, outcome, detail=""):
    when = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if c.get("pressed"):
        outcome += " (pressed 1)"
    fields = [when, c["line"].name, c["number"], outcome, " ".join(str(detail).split())]
    with open(os.path.join(messages, "calls.log"), "a") as f:
        f.write("\t".join(fields).rstrip("\t") + "\n")


def words(text):
    """What was said. whisper.cpp writes [BLANK_AUDIO], (silence) and the like where nobody speaks."""
    return " ".join(re.sub(r"\[[^\]]*\]|\([^)\d]*\)", " ", text).split())


def transcribe(cfg, wav, done):
    """Runs cfg['transcribe'] ({file} = the WAV, {base} = it without .wav; must write {base}.txt) in the
    background, then calls done(text or None)."""
    template = cfg.get("transcribe", "").strip()
    if not template:
        return done(None)
    base = wav[:-4]
    try:
        p = subprocess.Popen(command(template, file=wav, base=base), stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        log(f"transcribe did not start: {e}")
        return done(None)

    def exited(_pid, _status):
        p.returncode = _status            # reaped by GLib; keep Popen from waiting again
        try:
            with open(base + ".txt") as f:
                text = words(f.read())
        except OSError:
            text = ""
        if not text:
            log(f"no text for {os.path.basename(wav)}; keeping the audio")
        done(text or None)

    GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid, exited)
