"""The caller's words in small pieces, so that they are on the screen while they talk.
Reading the whole message again for every update got slower with every second, and slowest of all with the quiet seconds of the
hello in front (2026-12-27: the first words came 9 s and 17 s after the caller began). Here silence is left out, and a phrase that is
finished (a pause, or 8 s without one) is read once more and then kept. Only the phrase being spoken is read again and again."""
import array, struct, sys

STEP = 0.02                                                   # seconds per loudness value
LEAD, PAUSE, LONGEST = 0.3, 0.6, 8.0                          # kept before the first sound; ends a phrase; at most
FIRST, MORE = 0.6, 0.5                                        # speech before a first look; new sound before another
LOW, HIGH = 60, 600                                           # loudness (of 32768) that is never / always speech


def header(data):
    """(rate, channels, where the sound begins) of a 16 bit WAV, or None."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return None
    at, form = 12, None
    while at + 8 <= len(data):
        name, size = data[at:at + 4], struct.unpack_from("<I", data, at + 4)[0]
        if name == b"fmt " and at + 24 <= len(data):
            _kind, channels, rate, _b, _a, bits = struct.unpack_from("<HHIIHH", data, at + 8)
            form = (rate, channels) if bits == 16 and channels and rate else None
        if name == b"data":
            return form and (*form, at + 8)
        at += 8 + size + size % 2
    return None


class Phrases:
    """Follows a WAV while it is being written. look() -> (sound, finished) to have read, or None; read(text) is the answer."""

    def __init__(self, path):
        self.path, self.form, self.levels = path, None, []
        self.at, self.begin = 0, None                         # steps: searched up to here; the phrase began here
        self.done, self.now, self.out, self.seen = [], "", None, 0

    def listen(self):
        """The loudness of what is new in the file. False: not a sound this can follow."""
        with open(self.path, "rb") as f:
            if not self.form:
                head = f.read(4096)
                self.form = header(head)
                if not self.form:
                    return b"RIFF".startswith(head[:4])          # only just begun
            rate, channels, start = self.form
            size = int(rate * STEP) * channels * 2
            f.seek(start + len(self.levels) * size)
            data = f.read()
        for i in range(0, len(data) - size + 1, size):
            part = array.array("h", data[i:i + size])
            if sys.byteorder == "big":
                part.byteswap()
            some = part[::4]                                  # a quarter of it is enough to tell speech
            self.levels.append(sum(map(abs, some)) / len(some))
        return True

    def limit(self):
        recent = sorted(self.levels[-1500:])
        return min(HIGH, max(LOW, 2.5 * recent[len(recent) // 5]))

    def look(self):
        if self.out or not self.levels:
            return None
        loud, end = self.limit(), len(self.levels)
        if self.begin is None:
            first = next((i for i in range(self.at, end - 4) if sum(x > loud for x in self.levels[i:i + 5]) >= 3), None)
            if first is None:
                self.at = max(self.at, end - 5)
                return None
            self.begin, self.seen = max(self.at, first - round(LEAD / STEP)), 0
        spoken = quiet = 0
        for i in range(self.begin, end):
            if self.levels[i] > loud:
                spoken, quiet = spoken + 1, 0
            else:
                quiet += 1
            if spoken and quiet >= PAUSE / STEP and i - self.begin > PAUSE / STEP:
                return self.finished(i + 1, i + 1 - quiet // 2, spoken)
            if i + 1 - self.begin >= LONGEST / STEP:
                late = range(self.begin + round(LONGEST * .6 / STEP), i - 3)
                cut = min(late, key=lambda k: sum(self.levels[k:k + 5])) + 2       # between two words, if there is such a place
                return self.finished(cut, cut, spoken)
        if spoken * STEP < FIRST or (end - self.seen) * STEP < MORE:
            return None
        self.seen = end
        self.out = (None, spoken)
        return self.sound(self.begin, end), False

    def finished(self, upto, end, spoken):
        begin, self.begin, self.at = self.begin, None, upto
        if spoken * STEP < .1:                                # a click
            return None
        self.out = (upto, spoken)
        return self.sound(begin, end), True

    def sound(self, a, b):
        """A WAV of these steps, with quiet up to 1.2 s: whisper.cpp takes nothing under one second."""
        rate, channels, start = self.form
        size = int(rate * STEP) * channels * 2
        with open(self.path, "rb") as f:
            f.seek(start + a * size)
            data = f.read((b - a) * size)
        data += bytes(max(0, round(1.2 / STEP) * size - len(data)))
        return struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", len(data) + 36, b"WAVE", b"fmt ", 16, 1, channels, rate,
                           rate * channels * 2, channels * 2, 16, b"data", len(data)) + data

    def read(self, text):
        """The words of the last look; all words so far."""
        if self.out and self.out[0] is not None:
            self.done += [t] if (t := text or self.now) else []
            self.now = ""
        elif text:
            self.now = text
        self.out = None
        return " ".join(self.done + ([self.now] if self.now else []))
