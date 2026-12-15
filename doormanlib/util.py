"""Small helpers shared by the screener and the lines."""
import os, shlex, subprocess, wave
from datetime import datetime


def log(*a):
    print(datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def command(template, **values):
    """Split the template first, then fill each argument: a caller's number can never become shell code."""
    return [arg.format(**values) for arg in shlex.split(template)]


def wav_seconds(path):
    try:
        with wave.open(path) as w:
            return w.getnframes() / float(w.getframerate())
    except (OSError, wave.Error, EOFError):
        return 0.0


def make_silence(path, seconds=600, rate=8000):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with wave.open(path, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
            w.writeframes(b"\0\0" * rate * seconds)
    return path


def stop_procs(procs):
    for p in procs:
        if p.poll() is None:
            p.send_signal(2)          # SIGINT: pw-record finishes the file
            try:
                p.wait(3)
            except subprocess.TimeoutExpired:
                p.kill()
    procs.clear()
