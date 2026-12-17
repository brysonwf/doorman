#!/usr/bin/env python3
"""Step 2c of docs/kernel-incall.md: make the in-call pseudo-ports real DPCM back ends.
 - sound/soc/qcom/common.c: a dai-link with a platform but no codec becomes a back end with the dummy codec
   (DSP-internal ports such as the in-call pseudo-ports have no external codec; before, such a link was taken for a
   front end and opening MultiMedia -> Incall_Music failed with EINVAL)
 - the Duo 2 DT: dai-links "Incall Music" (VOICE_PLAYBACK_TX), "Incall Record DL" (VOICE_RECORD_RX),
   "Incall Record UL" (VOICE_RECORD_TX). Run in ~/duo2k/linux. Idempotent."""
import pathlib

C = pathlib.Path("sound/soc/qcom/common.c")
T = pathlib.Path("arch/arm64/boot/dts/qcom/sm8350-microsoft-surface-duo2.dts")


def edit(p, old, new):
    t = p.read_text()
    if new in t:
        return
    if t.count(old) != 1:
        raise SystemExit(f"{p}: anchor found {t.count(old)}x: {old[:60]!r}")
    p.write_text(t.replace(old, new))


edit(C, "\t\t} else {\n\t\t\t/* DPCM frontend */\n",
     "\t\t} else if (platform) {\n"
     "\t\t\t/* DPCM backend inside the DSP, no external codec (e.g. in-call record / music pseudo-ports) */\n"
     "\t\t\tlink->codecs\t = &snd_soc_dummy_dlc;\n\t\t\tlink->num_codecs = 1;\n"
     "\t\t\tlink->no_pcm = 1;\n\t\t\tlink->ignore_pmdown_time = 1;\n"
     "\t\t} else {\n\t\t\t/* DPCM frontend */\n")


def link(node, name, port):
    return (f"\n\t\t{node} {{\n\t\t\tlink-name = \"{name}\";\n\n\t\t\tcpu {{\n\t\t\t\tsound-dai = <&q6afedai {port}>;\n"
            "\t\t\t};\n\n\t\t\tplatform {\n\t\t\t\tsound-dai = <&q6routing>;\n\t\t\t};\n\t\t};\n")


VA_END = "\t\t\t\tsound-dai = <&vamacro 0>;\n\t\t\t};\n\n\t\t\tplatform {\n\t\t\t\tsound-dai = <&q6routing>;\n\t\t\t};\n\t\t};\n"
edit(T, VA_END, VA_END
     + link("incall-music-dai-link", "Incall Music", "VOICE_PLAYBACK_TX")
     + link("incall-rec-dl-dai-link", "Incall Record DL", "VOICE_RECORD_RX")
     + link("incall-rec-ul-dai-link", "Incall Record UL", "VOICE_RECORD_TX"))
print("step 2c applied")
