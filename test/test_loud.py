"""python3 test/test_loud.py: the voice gets louder, never clips, and silence stays silence."""
import array, math, os, sys, tempfile, unittest, wave
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from doormanlib import loud

RATE = 8000


def tone(db, seconds=1.0):
    top = 32767 * 10 ** (db / 20)
    return array.array("h", (int(top * math.sin(i * 0.5)) for i in range(int(RATE * seconds))))


class Loud(unittest.TestCase):
    def test_quiet_speech(self):
        a = loud.louder(tone(-18), RATE)
        self.assertAlmostEqual(20 * math.log10(loud.level(a, RATE // 20)), loud.SPEECH, delta=0.5)

    def test_a_loud_moment_is_not_cut(self):
        a = loud.louder(tone(-22, 2) + tone(-3, 0.05) + tone(-22, 2), RATE)
        self.assertLessEqual(max(map(abs, a)), 32767 * 10 ** (loud.PEAK / 20) + 1)

    def test_left_alone(self):
        for a in (tone(-2), array.array("h", [0] * RATE), array.array("h")):
            self.assertEqual(loud.louder(a, RATE), a)

    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "a.wav")
            with wave.open(f, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(tone(-18).tobytes())
            new = loud.copy(f, d)
            self.assertNotEqual(new, f)
            self.assertEqual(new, loud.copy(f, d))
            with wave.open(new) as w:
                self.assertEqual((w.getnframes(), w.getframerate()), (RATE, RATE))
            with open(f, "wb") as x:
                x.write(b"not a sound")
            self.assertEqual(loud.copy(f, d), f)


unittest.main()
