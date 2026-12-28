"""Makes hello.wav, what a caller hears first, in an open voice: Kokoro-82M (Apache 2.0, https://huggingface.co/hexgrad/Kokoro-82M).
Needs on any PC: pip install kokoro-onnx soundfile; ffmpeg; and beside each other in FOLDER kokoro-v1.0.onnx and voices-v1.0.bin from
https://github.com/thewh1teagle/kokoro-onnx/releases (model-files-v1.1).
  python tools/make-hello.py FOLDER [voice]     -> packaging/hello.wav (8 kHz, mono), which the packages ship
  voices, for example: af_heart (default), am_michael, bm_george"""
import os, subprocess, sys, tempfile

TEXT = "Hi, this is the Doorman app. Go ahead and talk: your words are being texted live, and they may pick up any second."
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packaging", "hello.wav")


def main(folder, voice="af_heart"):
    import soundfile
    from kokoro_onnx import Kokoro
    speaker = Kokoro(os.path.join(folder, "kokoro-v1.0.onnx"), os.path.join(folder, "voices-v1.0.bin"))
    sound, rate = speaker.create(TEXT, voice=voice, speed=1.05, lang="en-gb" if voice[0] == "b" else "en-us")
    with tempfile.TemporaryDirectory() as tmp:
        soundfile.write(os.path.join(tmp, "a.wav"), sound, rate)
        # no silence before or after it: the caller is to talk at once
        trim = "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(tmp, "a.wav"), "-af", trim, "-ar", "8000", "-ac", "1",
                        "-c:a", "pcm_s16le", OUT], check=True)
    print(f"{voice}: {len(sound) / rate:.1f} s -> {os.path.normpath(OUT)}")


if __name__ == "__main__":
    main(*sys.argv[1:3]) if len(sys.argv) > 1 else print(__doc__)
