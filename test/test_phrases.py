#!/usr/bin/env python3
"""The live words, phrase by phrase, with made-up sound: noise bursts for speech. Run: python3 test/test_phrases.py
With files: python3 test/test_phrases.py SOUND.wav ... follows each in real time through live.py; a stand-in takes as long as
whisper.cpp took on the Surface Duo 2 (0.7 s and 0.21 s for each second of sound, measured 2026-12-27)."""
import os, random, struct, sys, tempfile, time, unittest, wave
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from doormanlib import phrases

RATE = 16000


def sound(*parts, noise=0):
    """parts: seconds of speech (positive) or of quiet (negative)."""
    rnd, out = random.Random(1), []
    for p in parts:
        top = 5000 if p > 0 else noise
        out += [rnd.randint(-top, top) for _ in range(int(abs(p) * RATE))]
    return struct.pack(f"<{len(out)}h", *out)


def head():
    return struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 0x7fffffff, b"WAVE", b"fmt ", 16, 1, 1, RATE, RATE * 2, 2, 16, b"data", 0x7fffffff)


class PhrasesTest(unittest.TestCase):
    def follow(self, data, every=0.3, takes=0.0):
        """Grows the file; every look is (when, seconds of sound, finished)."""
        looks, busy = [], 0
        with tempfile.TemporaryDirectory() as t:
            path = os.path.join(t, "a.wav")
            p = phrases.Phrases(path)
            for n in range(int(len(data) / (RATE * 2 * every)) + 1):
                now = n * every
                with open(path, "wb") as f:
                    f.write(head() + data[:int(now * RATE) * 2])
                self.assertTrue(p.listen())
                if now < busy:
                    continue
                if p.out:
                    p.read(f"p{len(looks)}")
                if look := p.look():
                    looks.append((round(now, 1), round((len(look[0]) - 44) / RATE / 2, 1), look[1]))
                    busy = now + takes
        return looks, p

    def test_the_quiet_before_the_first_word_is_never_read(self):
        looks, _p = self.follow(sound(-15, 5, -2))
        self.assertTrue(15.6 <= looks[0][0] <= 16.2, looks)
        self.assertLess(looks[0][1], 2)

    def test_a_pause_ends_a_phrase_and_it_is_kept(self):
        looks, p = self.follow(sound(-1, 3, -2, 3, -2))
        self.assertEqual(sum(x[2] for x in looks), 2, looks)
        self.assertEqual(len(p.done), 2)

    def test_without_a_pause_it_is_cut_after_eight_seconds(self):
        looks, _p = self.follow(sound(-1, 30))
        self.assertLessEqual(max(x[1] for x in looks), 8.1)
        self.assertGreaterEqual(sum(x[2] for x in looks), 3)

    def test_every_moment_of_speech_is_in_a_finished_phrase(self):
        looks, _p = self.follow(sound(-1, 20, -2), takes=1.5)
        self.assertGreaterEqual(sum(x[1] for x in looks if x[2]), 20)

    def test_a_noisy_line_is_not_speech(self):
        looks, _p = self.follow(sound(-10, 3, -2, noise=300))
        self.assertGreaterEqual(looks[0][0], 10.5)

    def test_silence_and_a_click(self):
        self.assertEqual(self.follow(sound(-5, .04, -5))[0], [])

    def test_no_wav(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"audio\n")
        self.assertFalse(phrases.Phrases(f.name).listen())
        os.remove(f.name)


def real_time(path):
    from gi.repository import GLib
    from doormanlib import live
    with wave.open(path) as w:
        rate, data = w.getframerate(), w.readframes(w.getnframes())
    loop, t = GLib.MainLoop(), tempfile.mkdtemp()
    live.LIVE_TEXT, out = os.path.join(t, "live.txt"), os.path.join(t, "call.wav")
    slow = os.path.join(t, "slow.py")
    with open(slow, "w") as f:
        f.write("import sys, time, os\ns = (os.path.getsize(sys.argv[1]) - 44) / 32000\ntime.sleep(.7 + .21 * s)\n"
                "open(sys.argv[2] + '.txt', 'w').write(f'[ ]({s:.1f} s)')\n")
    cfg = {"transcribe": f"{sys.executable} {slow} {{file}} {{base}}", "live_seconds": "0.3", "live_notify": ""}

    class Cfg(dict):
        getfloat = staticmethod(lambda k, fallback=0: float(cfg.get(k, fallback)))
        getboolean = staticmethod(lambda k, fallback=True: True)
    c, start = {"stage": "recording", "number": "555", "recorded": time.time()}, time.time()
    size = len(head())

    def grow():
        n = min(len(data), int((time.time() - start) * rate) * 2)
        with open(out, "ab") as f:
            f.write(data[f.tell() - size:n])
        return n < len(data) or (GLib.timeout_add(4000, loop.quit) and False)
    with open(out, "wb") as f:
        f.write(head())
    show = live.Live.show

    def shown(self, call, *a):
        old = call.get("heard")
        show(self, call, *a)
        if call.get("heard") != old:
            print(f"  {time.time() - start:5.1f} s  {call['heard']}", flush=True)
    live.Live.show = shown
    GLib.timeout_add(100, grow)
    live.Live(Cfg(cfg)).start(c, out)
    loop.run()
    c["stage"], live.Live.show = "over", show


if __name__ == "__main__":
    if sys.argv[1:] == ["speech"]:                            # for test_texts.py
        sys.stdout.buffer.write(head() + sound(-1, 3, -1))
    elif len(sys.argv) > 1 and sys.argv[1].endswith(".wav"):
        for wav in sys.argv[1:]:
            print(wav)
            real_time(wav)
    else:
        unittest.main()
