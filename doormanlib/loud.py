"""Doorman's voice, louder: a call's own sound path has no volume (Bryson 2026-12-23, of a voicemail: "a bit low volume")."""
import array, math, os, sys, wave
from .util import log

SPEECH, PEAK, MOST = -10.0, -1.0, 12.0        # dB: how loud speech gets, never above, and the most that is added


def level(a, step):
    """Loudness of the parts that are not silence, 0..1."""
    parts = [sum(x * x for x in a[i:i + step]) / step for i in range(0, len(a) - step + 1, step)]
    parts = [p for p in parts if p > 200 * 200]
    return math.sqrt(sum(parts) / len(parts)) / 32768 if parts else 0.0


def louder(a, rate):
    """The samples with speech at SPEECH; loud moments are turned down smoothly instead of being cut off."""
    now = level(a, max(1, rate // 20))
    if not now:
        return a
    gain = 10 ** (min(MOST, SPEECH - 20 * math.log10(now)) / 20)
    if gain <= 1:
        return a
    top, step = 32767 * 10 ** (PEAK / 20), max(1, rate // 200)
    most = [min(gain, top / max(1, max(map(abs, a[i:i + step])))) for i in range(0, len(a), step)]
    at = [min(most[max(0, i - 2):i + 2]) for i in range(len(most) + 1)]     # at the edge of each 5 ms: ready before a peak
    out = array.array("h", bytes(2 * len(a)))
    for i, x in enumerate(a):
        n, part = divmod(i, step)
        out[i] = int(x * (at[n] + (at[n + 1] - at[n]) * part / step))
    return out


def copy(path, folder):
    """A louder copy of a WAV (kept until the file changes), or the file itself if that does not work."""
    try:
        s = os.stat(path)
        new = os.path.join(folder, "doorman-loud-" + os.path.basename(path))
        if os.path.exists(new) and os.stat(new).st_mtime_ns == s.st_mtime_ns:
            return new
        with wave.open(path) as w:
            p, a = w.getparams(), array.array("h")
            if p.sampwidth != 2 or p.nchannels != 1 or sys.byteorder != "little":
                return path
            a.frombytes(w.readframes(p.nframes))
        with wave.open(new + ".new", "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(p.framerate)
            w.writeframes(louder(a, p.framerate).tobytes())
        os.utime(new + ".new", ns=(s.st_atime_ns, s.st_mtime_ns))
        os.replace(new + ".new", new)
        return new
    except (OSError, wave.Error, EOFError, ValueError) as e:
        log(f"not made louder: {e}")
        return path


__all__ = ["copy", "louder", "level"]
